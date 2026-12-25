"""The meal planner's door: the calls for meals, diets, skips and shopping.

It borrows the club office's one lock and its way of knowing who is asking, so a meal change
is saved, logged and followed by the due work in the same way as any other change. The rules
themselves are in `meal_rules`, the reading of requests in `meal_input`.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from . import checks
from . import meal_input as read
from . import meal_rules as rules
from . import meal_words as words
from .clock import member_zone, write_time
from .meals_when import answer_by
from .meal_records import Diet, Meal, Shopped, TripMeals
from .notices import Notice
from .office import Caller, ClubOffice
from .places import LONG_AGO, TripPlaces
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found, organisers_only

PLAN_KEYS = ("name", "kind", "ingredients", "variants", "date")
ROLE_KEYS = ("cook", "shopper")


class MealDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def routes(self) -> list[tuple[str, str, object]]:
        return [
            ("PUT", r"/diet", lambda caller, body, query: self.set_diet(caller, body)),
            ("GET", r"/diet", lambda caller, body, query: self.show_diet(caller)),
            ("POST", r"/trips/(\d+)/meals", lambda caller, body, query, trip_id: (201, self.add_meal(caller, trip_id, body))),
            ("GET", r"/trips/(\d+)/meals", lambda caller, body, query, trip_id: self.list_meals(caller, trip_id, query)),
            ("PATCH", r"/trips/(\d+)/meals/(\d+)", lambda caller, body, query, trip_id, meal_id: self.change_meal(caller, trip_id, meal_id, body)),
            ("DELETE", r"/trips/(\d+)/meals/(\d+)", lambda caller, body, query, trip_id, meal_id: self.remove_meal(caller, trip_id, meal_id)),
            ("POST", r"/trips/(\d+)/meals/(\d+)/volunteer", lambda caller, body, query, trip_id, meal_id: self.volunteer(caller, trip_id, meal_id, body)),
            ("POST", r"/trips/(\d+)/meals/(\d+)/brief", lambda caller, body, query, trip_id, meal_id: self.brief(caller, trip_id, meal_id)),
            ("POST", r"/trips/(\d+)/meals/(\d+)/attendance", lambda caller, body, query, trip_id, meal_id: self.set_attendance(caller, trip_id, meal_id, body)),
            ("POST", r"/trips/(\d+)/menu", lambda caller, body, query, trip_id: self.send_menu(caller, trip_id, body)),
            ("GET", r"/trips/(\d+)/menu", lambda caller, body, query, trip_id: self.show_menu(caller, trip_id)),
            ("GET", r"/trips/(\d+)/shopping", lambda caller, body, query, trip_id: self.shopping(caller, trip_id)),
            ("POST", r"/trips/(\d+)/shopping/done", lambda caller, body, query, trip_id: self.shopping_done(caller, trip_id, body)),
            ("GET", r"/trips/(\d+)/shopping/print", lambda caller, body, query, trip_id: self.print_sheet(caller, trip_id)),
        ]

    # ----- diets ---------------------------------------------------------------------------

    def set_diet(self, caller: Caller, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            current = places.record.diets.get(member.id) or Diet()
            diet = current.diet
            if "diet" in body:
                diet = read.diet(body, "diet", self.office.settings.meals)
            allergies = read.words(body["allergies"], "allergies") if "allergies" in body else current.allergies
            notes = (checks.text(body, "notes", "notes", required=False) if "notes" in body else current.notes) or ""
            places.record.diets[member.id] = Diet(diet, allergies, notes)
            return {}

    def show_diet(self, caller: Caller) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            return (places.record.diets.get(member.id) or Diet()).to_dict()

    # ----- the plan --------------------------------------------------------------

    def add_meal(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            self._plan_may_change(trip, places)
            settings = self.office.settings.meals
            meal_id = self._plan(places, trip).next_id
            meal = Meal(meal_id, checks.text(body, "name", "meal name") or "", read.kind(body, settings),
                        read.ingredients(body.get("ingredients", []), settings),
                        read.variants(body.get("variants", {}), settings),
                        date=read.day_or_none(body, "date"))
            if not meal.name:
                raise bad_request("Please give the meal a name.")
            self._set_roles(places, trip, meal, body)
            plan = self._plan(places, trip)
            plan.meals.append(meal)
            plan.next_id += 1
            self.office._log(places, organiser, "added a meal to the meal plan", trip=trip)
            return {"id": meal.id}

    def change_meal(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            if any(key in body for key in PLAN_KEYS) or not any(key in body for key in ROLE_KEYS):
                self._plan_may_change(trip, places)  # who cooks and shops may still change after the lock
            elif trip.cancelled:
                raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
            settings = self.office.settings.meals
            date = read.day_or_none(body, "date")  # read first: a bad date changes nothing
            if "name" in body:
                meal.name = checks.text(body, "name", "meal name") or meal.name
            if "kind" in body:
                meal.kind = read.kind(body, settings)
            if "ingredients" in body:
                meal.ingredients = read.ingredients(body["ingredients"], settings)
            if "variants" in body:
                meal.variants = read.variants(body["variants"], settings)
            self._set_roles(places, trip, meal, body)
            if "date" in body:
                old_date, meal.date = meal.date, date
                if old_date is not None and date is not None and date != old_date:
                    self._move_meal(places, trip, meal)
            self.office._log(places, organiser, "changed a meal in the meal plan", trip=trip)
            return {}

    def _move_meal(self, places: TripPlaces, trip: Trip, meal: Meal) -> None:
        """Tell everyone going of the new day. Skips were answers for the old day, so they are dropped."""
        new_date = _day_text(meal.date)
        for booking in trip.going:
            member = places.record.member(booking.member_id)
            if member is None or not member.active:
                continue
            ask_again = "\nPlease tell us again if you will not eat it.\n" if member.id in meal.skipped else ""
            places.notices.append(Notice(words.MOVED, member.id, trip.id,
                                         {"meal_name": meal.name, "new_date": new_date, "ask_again": ask_again}))
        meal.skipped = []

    def remove_meal(self, caller: Caller, trip_id: int, meal_id: int) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            self._plan_may_change(trip, places)
            self._plan(places, trip).meals.remove(meal)
            self.office._log(places, organiser, "removed a meal from the meal plan", trip=trip)
            return {}

    def _plan_may_change(self, trip: Trip, places: TripPlaces) -> None:
        if trip.cancelled:
            raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
        hours = self.office.settings.meals.lock_hours
        if places.now >= trip.starts_at - timedelta(hours=hours):
            raise Refusal(409, "The meal plan is locked now because the trip is close, so meals "
                               "and ingredients can no longer change.", "meals_locked")

    def _set_roles(self, places: TripPlaces, trip: Trip, meal: Meal, body: dict) -> None:
        for role in ROLE_KEYS:
            if role not in body:
                continue
            holder = read.member_or_none(body, role)
            if holder is not None and not trip.is_going(holder):
                raise Refusal(409, f"The {role} must be a member who is going on the trip.", f"{role}_not_going")
            setattr(meal, role, holder)

    # ----- reading -----------------------------------------------------------------------------

    def list_meals(self, caller: Caller, trip_id: int, query: dict) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meals = self.meals_in_order(places, trip)
            if "date" in query:
                wanted = read.day(query["date"][0])
                meals = [meal for meal in meals if meal.date == wanted]
            return {"meals": [self._view(places, trip, meal, viewer) for meal in meals]}

    def meals_in_order(self, places: TripPlaces, trip: Trip) -> list[Meal]:
        """Dated meals first, earliest first; the sort keeps the order of adding otherwise."""
        plan = places.record.meal_plans.get(trip.id) or TripMeals()
        return sorted(plan.meals, key=lambda meal: (meal.date is None, meal.date or ""))

    def _view(self, places: TripPlaces, trip: Trip, meal: Meal, viewer: Member) -> dict:
        record = places.record
        settings = self.office.settings.meals
        eating = rules.eaters(record, trip, meal)
        view = {"id": meal.id, "name": meal.name, "kind": meal.kind, "date": meal.date, "cook": meal.cook, "shopper": meal.shopper,
                "cook_name": self.holder_name(record, meal.cook, viewer),
                "shopper_name": self.holder_name(record, meal.shopper, viewer),
                "ingredients": [i.to_dict() for i in meal.ingredients],
                "variants": {diet: [i.to_dict() for i in items] for diet, items in meal.variants.items()},
                "headcount": len(eating)}
        if trip.is_going(viewer.id):
            view["eating"] = viewer.id not in meal.skipped
            answer_by = self._answer_by(meal, viewer)
            view["answer_by"] = None if answer_by is None else write_time(answer_by)
        if viewer.organiser or viewer.id == meal.cook:
            view["diets"] = rules.diet_counts(eating)
            view["allergy_flags"] = rules.allergy_flags(eating, meal, settings)
        if viewer.organiser:
            view["people"] = [{"member_id": e.member_id, "name": record.member(e.member_id).shown_name,
                               "diet": e.diet, "allergies": list(e.allergies)}
                              for e in eating if not e.is_guest]
        return view

    def _answer_by(self, meal: Meal, member: Member) -> datetime | None:
        """From when this member's own answer is refused: the start of the meal's day where they are."""
        return answer_by(meal, member, self.office.settings)

    def holder_name(self, record: ClubRecord, holder: int | None, viewer: Member) -> str | None:
        if holder is None:
            return None
        member = record.member(holder)
        return member.name_seen_by(viewer) if member else "Former member"

    def _plan(self, places: TripPlaces, trip: Trip) -> TripMeals:
        return places.record.meal_plans.setdefault(trip.id, TripMeals())

    def _meal(self, places: TripPlaces, trip: Trip, meal_id: int) -> Meal:
        meal = (places.record.meal_plans.get(trip.id) or TripMeals()).meal(meal_id)
        if meal is None:
            raise not_found("meal")
        return meal

    # ----- volunteering -------------------------------------------------------------------------

    def volunteer(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        """A member going on the trip takes the cook's or shopper's job, or gives it up."""
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            role = body.get("role")
            if role not in ROLE_KEYS:
                raise bad_request("Please say which job: cook or shopper.", "role_bad")
            taking = body.get("volunteer", True)
            if not isinstance(taking, bool):
                raise bad_request("Volunteer must be true or false.", "volunteer_bad")
            if trip.cancelled:
                raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
            if trip.has_started(places.now):
                raise Refusal(409, "This trip has already started, so its jobs can no longer change.",
                              "trip_started")
            if not trip.is_going(member.id):
                raise Refusal(409, "Only a member who is going on the trip can volunteer.", "not_going")
            holder = getattr(meal, role)
            if taking:
                if holder not in (None, member.id):
                    raise Refusal(409, f"Someone else already has the {role}'s job for this meal.", "role_taken")
                setattr(meal, role, member.id)
                if role == "cook" and holder is None:
                    self._tell_cook(places, trip, meal)
            elif holder == member.id:
                setattr(meal, role, None)
            return {}

    # ----- what to cook for ---------------------------------------------------------------------

    def brief(self, caller: Caller, trip_id: int, meal_id: int) -> dict:
        """An organiser or the cook asks for the cook's mail again."""
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            if not member.organiser and member.id != meal.cook:
                raise Refusal(403, "Only an organiser or this meal's cook can ask for that.", "not_cook")
            if trip.cancelled:
                raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
            if meal.cook is None:
                raise Refusal(409, "This meal has no cook yet.", "no_cook")
            self._tell_cook(places, trip, meal)
            return {}

    def _tell_cook(self, places: TripPlaces, trip: Trip, meal: Meal) -> None:
        summary = rules.cooking_summary(rules.eaters(places.record, trip, meal))
        places.notices.append(Notice(words.COOK, meal.cook, trip.id, {"meal_name": meal.name, "summary": summary}))

    # ----- skipping a meal ---------------------------------------------------------------------

    def set_attendance(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            eating = body.get("eating")
            if not isinstance(eating, bool):
                raise bad_request("Please say whether you are eating, true or false.")
            named = checks.whole_number(body, "member_id", "member number", required=False)
            if named not in (None, member.id) and not member.organiser:
                raise Refusal(403, "Only an organiser can answer for someone else.", "organiser_only")
            whose = member.id if named is None else named
            if not trip.is_going(whose):
                raise Refusal(409, "Only a member who is going on the trip can say whether they are eating.",
                              "not_going")
            if not (member.organiser and named is not None):
                answer_by = self._answer_by(meal, member)
                if answer_by is not None and places.now >= answer_by:
                    raise Refusal(409, "Answers for this meal closed at the end of the day before it. "
                                       "Please ask an organiser to change yours.", "answers_closed")
            if eating and whose in meal.skipped:
                meal.skipped.remove(whose)
            elif not eating and whose not in meal.skipped:
                meal.skipped.append(whose)
            if whose != member.id:
                self.office._log(places, member, "changed whether a member is eating a meal", trip=trip)
            return {"eating": eating}

    # ----- the menu by mail ---------------------------------------------------------------------

    MENU_LONGEST = 500

    def send_menu(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            sender = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not (sender.organiser or trip.leader_id == sender.id):
                raise Refusal(403, "Only an organiser or the trip's leader can send the menu.", "menu_not_allowed")
            text = None
            if "text" in body:
                text = checks.text(body, "text", "text", required=True)
                if not text or len(text) > self.MENU_LONGEST:
                    raise bad_request(f"The text must be 1 to {self.MENU_LONGEST} characters.", "text_bad")
            with self.office._refusal_logged(places, sender, "sent the menu to a trip", trip=trip):
                self._menu_plan(places, trip)
            sent = 0
            for booking in trip.going:
                member = places.record.member(booking.member_id)
                if member is not None and member.active and (member.id != sender.id or sender.own_copies):
                    places.notices.append(Notice(words.MENU, member.id, trip.id,
                                                 {"menu_text": text} if text else {}))
                    sent += 1
            self.office._log(places, sender, "sent the menu to a trip", trip=trip)
            return {"sent": sent}

    def show_menu(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            reader = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not (reader.organiser or trip.is_going(reader.id)):
                raise Refusal(403, "Only an organiser or someone going on the trip can read its menu.", "menu_not_allowed")
            self._menu_plan(places, trip, cancelled_matters=False)
            return {"text": self.office.post.menu_mail_text(places.record, trip, reader, places.now)}

    def _menu_plan(self, places: TripPlaces, trip: Trip, cancelled_matters: bool = True) -> None:
        plan = places.record.meal_plans.get(trip.id)
        if cancelled_matters and trip.cancelled:
            raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
        if plan is None or not plan.meals:
            raise Refusal(409, "This trip has no meals yet.", "no_meals")

    # ----- shopping --------------------------------------------------------------------

    def shopping(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            trip, plan = self._shopping_access(places, caller, trip_id)
            needs = rules.shopping_needs(places.record, trip, plan, self.office.settings.meals)
            shopped = plan.shopped
            reply = {"items": rules.lines(needs), "headcount": trip.people_going(), "shopped": shopped is not None}
            if shopped is not None:
                reply["bought"] = _bought_lines(shopped, needs)
                reply["top_up"] = rules.lines(rules.top_up(needs, shopped.bought))
            return reply

    def shopping_done(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            trip, plan = self._shopping_access(places, caller, trip_id)
            who = self.office._who(places, caller)
            needs = rules.shopping_needs(places.record, trip, plan, self.office.settings.meals)
            bought = {key: line["quantity"] for key, line in needs.items()}
            if "bought" in body:
                bought = _read_bought(body["bought"])
            reply = {}
            if body.get("amount") is not None:  # last thing that can refuse, so nothing is half done
                budget = self.office._budget(places)
                cost_id = budget.record_shopping(trip, who, plan.shopping_cost_id, body["amount"])
                plan = self._plan(places, trip)  # a trip with no meals yet must still remember the cost
                plan.shopping_cost_id = reply["cost_id"] = cost_id
            plan.shopped = Shopped(_when(places), who.id, bought)
            self.office._log(places, who, "marked the shopping done", trip=trip)
            return reply

    def print_sheet(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            trip, plan = self._shopping_access(places, caller, trip_id)
            needs = rules.shopping_needs(places.record, trip, plan, self.office.settings.meals)
            lines = "\n".join(f"{line['item']}: {line['quantity']} {line['unit']}" for line in rules.lines(needs))
            _, text = self.office.post.wording.write(
                words.SHEET, {"trip_title": trip.title, "going": trip.people_going(), "lines": lines})
            return {"text": text.strip("\n")}

    def _shopping_access(self, places: TripPlaces, caller: Caller, trip_id: int) -> tuple[Trip, TripMeals]:
        who = self.office._who(places, caller)
        trip = self.office._trip(trip_id)
        plan = places.record.meal_plans.get(trip.id) or TripMeals()
        if not who.organiser and not any(meal.shopper == who.id for meal in plan.meals):
            raise organisers_only()
        return trip, plan


def _day_text(value: str) -> str:
    """'Sunday 2 May 2027'."""
    day = date.fromisoformat(value)
    return f"{day:%A} {day.day} {day:%B} {day.year}"


def _when(places: TripPlaces) -> str:
    return write_time(places.now)


def _read_bought(raw: object) -> dict[str, float]:
    if not isinstance(raw, list):
        raise bad_request("What was bought must be a list of items, quantities and units.")
    bought = {}
    for entry in raw:
        if (not isinstance(entry, dict) or not isinstance(entry.get("item"), str)
                or entry.get("unit") not in ("g", "ml", "each")
                or isinstance(entry.get("quantity"), bool) or not isinstance(entry.get("quantity"), (int, float))):
            raise bad_request("Each item bought needs an item, a quantity and a unit.")
        bought[f"{entry['item'].strip().lower()}|{entry['unit']}"] = entry["quantity"]
    return bought


def _bought_lines(shopped: Shopped, needs: dict) -> list[dict]:
    lines = []
    for key, quantity in sorted(shopped.bought.items()):
        item, unit = key.rsplit("|", 1)
        lines.append({"item": item, "quantity": quantity, "unit": unit})
    return lines

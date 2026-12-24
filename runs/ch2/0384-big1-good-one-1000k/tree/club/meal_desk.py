"""The meal planner's door: the calls for meals, diets, skips and shopping.

It borrows the club office's one lock and its way of knowing who is asking, so a meal change
is saved, logged and followed by the due work in the same way as any other change. The rules
themselves are in `meal_rules`, the reading of requests in `meal_input`.
"""

from __future__ import annotations

from datetime import date, timedelta

from . import checks
from . import meal_input as read
from . import meal_rules as rules
from . import meal_words as words
from .clock import day_text, write_time
from .zones import start_of_day, zone_of
from .meal_records import Diet, Meal, Shopped, TripMeals
from .office import Caller, ClubOffice
from .notices import Notice
from .places import TripPlaces
from .records import Member, Trip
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
            ("POST", r"/trips/(\d+)/meals/(\d+)/attendance", lambda caller, body, query, trip_id, meal_id: self.set_attendance(caller, trip_id, meal_id, body)),
            ("POST", r"/trips/(\d+)/meals/(\d+)/volunteer", lambda caller, body, query, trip_id, meal_id: self.volunteer(caller, trip_id, meal_id, body)),
            ("POST", r"/trips/(\d+)/meals/(\d+)/brief", lambda caller, body, query, trip_id, meal_id: self.brief(caller, trip_id, meal_id)),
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
                diet = (checks.text(body, "diet", "diet") or "").lower()
                if diet not in self.office.settings.meals.known_diets():
                    raise bad_request("That diet is not one the club plans meals for.")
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
                        read.variants(body.get("variants", {}), settings))
            if not meal.name:
                raise bad_request("Please give the meal a name.")
            meal.date = _day_text(checks.day(body, "date", "meal date"))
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
            new_date = _day_text(checks.day(body, "date", "meal date")) if "date" in body else None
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
                self._move(places, trip, meal, new_date)
            self.office._log(places, organiser, "changed a meal in the meal plan", trip=trip)
            return {}

    def _move(self, places: TripPlaces, trip: Trip, meal: Meal, new_date: str | None) -> None:
        """A meal given another day: those going are told, and anyone who said they would skip it is
        eating again, having answered for another day."""
        old_date, meal.date = meal.date, new_date
        if not old_date or not new_date or old_date == new_date:
            return
        skipped, meal.skipped = list(meal.skipped), []
        for booking in trip.going:
            member = places.record.member(booking.member_id)
            if member is None or not member.active:
                continue
            again = "Please tell us again if you will not eat it.\n\n" if member.id in skipped else ""
            places.notices.append(Notice(words.MOVED, member.id, trip.id, {
                "meal_name": meal.name, "meal_date": day_text(date.fromisoformat(new_date)), "note": again}))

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

    def list_meals(self, caller: Caller, trip_id: int, query: dict | None = None) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            plan = places.record.meal_plans.get(trip.id) or TripMeals()
            meals = in_date_order(plan.meals)
            if query and "date" in query:
                wanted = query["date"][0]
                if checks.read_day(wanted) is None:
                    raise bad_request("The date must be a real date written like 2027-05-01.", "date_bad")
                meals = [meal for meal in meals if meal.date == wanted]
            return {"meals": [self._view(places, trip, meal, viewer) for meal in meals]}

    def _view(self, places: TripPlaces, trip: Trip, meal: Meal, viewer: Member) -> dict:
        record = places.record
        settings = self.office.settings.meals
        eating = rules.eaters(record, trip, meal)
        view = {"id": meal.id, "name": meal.name, "kind": meal.kind, "date": meal.date, "cook": meal.cook, "shopper": meal.shopper,
                "cook_name": self._job_holder(record, meal.cook, viewer),
                "shopper_name": self._job_holder(record, meal.shopper, viewer),
                "ingredients": [i.to_dict() for i in meal.ingredients],
                "variants": {diet: [i.to_dict() for i in items] for diet, items in meal.variants.items()},
                "headcount": len(eating)}
        if trip.is_going(viewer.id):
            view["eating"] = viewer.id not in meal.skipped
            closes = self.answer_by(places, meal, viewer)
            view["answer_by"] = write_time(closes) if closes is not None else None
        if viewer.organiser or viewer.id == meal.cook:
            view["diets"] = rules.diet_counts(eating)
            view["allergy_flags"] = rules.allergy_flags(eating, meal, settings)
        if viewer.organiser:
            view["people"] = [{"member_id": e.member_id, "name": record.member(e.member_id).name,
                               "diet": e.diet, "allergies": list(e.allergies)}
                              for e in eating if not e.is_guest]
        return view

    def _job_holder(self, record, member_id: int | None, viewer: Member) -> str | None:
        if member_id is None:
            return None
        holder = record.member(member_id)
        return holder.name_for(viewer) if holder else "Former member"

    def volunteer(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        """A member going on the trip takes a job on a meal, or gives it up."""
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            role = body.get("role")
            if role not in ROLE_KEYS:
                raise bad_request("The role must be cook or shopper.", "role_bad")
            taking = body.get("volunteer", True)
            if not isinstance(taking, bool):
                raise bad_request("Volunteering must be true or false.", "volunteer_bad")
            if not trip.is_open(places.now):
                raise Refusal(409, "That trip is cancelled or has started, so its jobs cannot change.",
                              "trip_closed")
            if not trip.is_going(member.id):
                raise Refusal(409, "Only a member who is going on the trip can take a job on it.", "not_going")
            holder = getattr(meal, role)
            if taking:
                if holder not in (None, member.id):
                    raise Refusal(409, f"Someone else is already the {role} for this meal.", f"{role}_taken")
                setattr(meal, role, member.id)
                if role == "cook" and holder is None:
                    self._send_brief(places, trip, meal)
            elif holder == member.id:
                setattr(meal, role, None)
            return {}

    def brief(self, caller: Caller, trip_id: int, meal_id: int) -> dict:
        """Send the cook what they need to know: an organiser or the cook asks."""
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            if not member.organiser and member.id != meal.cook:
                raise Refusal(403, "Only an organiser or the cook can ask for the cook's brief.", "not_the_cook")
            if meal.cook is None:
                raise Refusal(409, "This meal has no cook yet, so there is nobody to send the brief to.",
                              "no_cook")
            self._send_brief(places, trip, meal)
            return {}

    def _send_brief(self, places: TripPlaces, trip: Trip, meal: Meal) -> None:
        cook = places.record.member(meal.cook)
        if cook is None or not cook.active:
            return
        people = rules.eaters(places.record, trip, meal)
        places.notices.append(Notice(words.COOK_BRIEF, cook.id, trip.id,
                                     {"meal_name": meal.name, "brief": rules.cook_brief(people)}))

    def _plan(self, places: TripPlaces, trip: Trip) -> TripMeals:
        return places.record.meal_plans.setdefault(trip.id, TripMeals())

    def _meal(self, places: TripPlaces, trip: Trip, meal_id: int) -> Meal:
        meal = (places.record.meal_plans.get(trip.id) or TripMeals()).meal(meal_id)
        if meal is None:
            raise not_found("meal")
        return meal

    # ----- skipping a meal ---------------------------------------------------------------------

    def set_attendance(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self.office._work() as places:
            asker = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            eating = body.get("eating")
            if not isinstance(eating, bool):
                raise bad_request("Please say whether you are eating, true or false.")
            member, _ = self.office._member_acted_for(asker, body)
            if not trip.is_going(member.id):
                raise Refusal(409, "Only a member who is going on the trip can say whether they are eating.",
                              "not_going")
            organiser_says = asker.organiser and "member_id" in body
            closes = self.answer_by(places, meal, member)
            if not organiser_says and closes is not None and places.now >= closes:
                raise Refusal(409, "The time to say whether you are eating this meal has passed.",
                              "answers_closed")
            if eating and member.id in meal.skipped:
                meal.skipped.remove(member.id)
            elif not eating and member.id not in meal.skipped:
                meal.skipped.append(member.id)
            return {"eating": eating}

    def answer_by(self, places: TripPlaces, meal: Meal, member: Member):
        """When a member's answer about this meal stops being taken, or None: the end of the day
        before the meal's date, where the member is."""
        if not self.office.settings.meals.answers_close_day_before or not meal.date:
            return None
        day = checks.read_day(meal.date)
        if day is None:
            return None
        return start_of_day(day, zone_of(member, places.settings))

    # ----- shopping --------------------------------------------------------------------

    def shopping(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            trip, plan = self._shopping_access(places, caller, trip_id)
            needs = rules.shopping_needs(places.record, trip, plan, self.office.settings.meals)
            shopped = plan.shopped
            reply = {"items": rules.lines(needs), "headcount": trip.places_taken(), "shopped": shopped is not None}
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
            budget = self.office._budget(places)
            receipt = budget.check_shopping_amount(trip, body) if body.get("amount") is not None else None
            plan.shopped = Shopped(_when(places), who.id, bought)
            self.office._log(places, who, "marked the shopping done", trip=trip)
            if receipt is None:
                return {}
            return {"cost_id": budget.record_shopping(trip, who, receipt)}

    def print_sheet(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            trip, plan = self._shopping_access(places, caller, trip_id)
            needs = rules.shopping_needs(places.record, trip, plan, self.office.settings.meals)
            lines = "\n".join(f"{line['item']}: {line['quantity']} {line['unit']}" for line in rules.lines(needs))
            _, text = self.office.post.wording.write(
                words.SHEET, {"trip_title": trip.title, "going": trip.places_taken(), "lines": lines})
            return {"text": text.strip("\n")}

    def _shopping_access(self, places: TripPlaces, caller: Caller, trip_id: int) -> tuple[Trip, TripMeals]:
        who = self.office._who(places, caller)
        trip = self.office._trip(trip_id)
        plan = places.record.meal_plans.get(trip.id) or TripMeals()
        if not who.organiser and not any(meal.shopper == who.id for meal in plan.meals):
            raise organisers_only()
        return trip, plan


def _day_text(day) -> str | None:
    return day.isoformat() if day is not None else None


def in_date_order(meals: list[Meal]) -> list[Meal]:
    """Meals with a date first, earliest first; then those without one; each in the order added."""
    dated = sorted((meal for meal in meals if meal.date), key=lambda meal: meal.date)
    return dated + [meal for meal in meals if not meal.date]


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

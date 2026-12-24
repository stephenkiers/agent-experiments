"""The meal planner's door: the calls for meals, diets, skips and shopping.

It borrows the club office's one lock and its way of knowing who is asking, so a meal change
is saved, logged and followed by the due work in the same way as any other change. The rules
themselves are in `meal_rules`, the reading of requests in `meal_input`.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from . import checks
from .clock import write_time
from . import meal_input as read
from . import meal_rules as rules
from . import meal_words as words
from .meal_records import Diet, Meal, Shopped, TripMeals
from .notices import Notice
from .office import Caller, ClubOffice
from .places import TripPlaces
from .records import Member, Trip
from .zones import zone_of
from .refusals import Refusal, bad_request, not_found, organisers_only

PLAN_KEYS = ("name", "date", "kind", "ingredients", "variants")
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
            day = read.date_of(body)
            meal = Meal(meal_id, checks.text(body, "name", "meal name") or "", read.kind(body, settings),
                        read.ingredients(body.get("ingredients", []), settings),
                        read.variants(body.get("variants", {}), settings), date=day)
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
            day = read.date_of(body) if "date" in body else None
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
                moved_from = meal.date
                meal.date = day
                if moved_from is not None and day is not None and day != moved_from:
                    self._tell_moved(places, trip, meal)
            self.office._log(places, organiser, "changed a meal in the meal plan", trip=trip)
            return {}

    def _tell_moved(self, places: TripPlaces, trip: Trip, meal: Meal) -> None:
        """Mail everyone going that the meal has a new day; those who had skipped it eat again."""
        when = date.fromisoformat(meal.date)
        new_date = f"{when:%A} {when.day} {when:%B %Y}"
        skipped = set(meal.skipped)
        meal.skipped = []
        for member_id in dict.fromkeys(b.member_id for b in trip.going):
            again = "Please tell us again if you will not eat it.\n\n" if member_id in skipped else ""
            places.notices.append(Notice(words.MOVED, member_id, trip.id,
                                         {"meal_name": meal.name, "new_date": new_date, "again": again}))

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
        wanted = None
        if query and query.get("date"):
            wanted = read.day_text(query["date"][0])
        elif query and "date" in query:
            wanted = read.day_text("")
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            return {"meals": self.meals_of(places, trip, viewer, wanted)}

    def meals_of(self, places: TripPlaces, trip: Trip, viewer: Member, wanted: str | None = None) -> list[dict]:
        plan = places.record.meal_plans.get(trip.id) or TripMeals()
        meals = [m for m in plan.meals if wanted is None or m.date == wanted]
        meals = sorted(meals, key=lambda m: (m.date is None, m.date or ""))   # stable: added order kept
        return [self._view(places, trip, meal, viewer) for meal in meals]

    def _view(self, places: TripPlaces, trip: Trip, meal: Meal, viewer: Member) -> dict:
        record = places.record
        settings = self.office.settings.meals
        eating = rules.eaters(record, trip, meal)
        view = {"id": meal.id, "name": meal.name, "kind": meal.kind, "date": meal.date, "cook": meal.cook, "shopper": meal.shopper,
                "cook_name": self._name_for(record, meal.cook, viewer),
                "shopper_name": self._name_for(record, meal.shopper, viewer),
                "ingredients": [i.to_dict() for i in meal.ingredients],
                "variants": {diet: [i.to_dict() for i in items] for diet, items in meal.variants.items()},
                "headcount": len(eating)}
        if trip.is_going(viewer.id):
            view["eating"] = viewer.id not in meal.skipped
            closes = self._answer_by(meal, viewer)
            view["answer_by"] = write_time(closes) if closes else None
        if viewer.organiser or viewer.id == meal.cook:
            view["diets"] = rules.diet_counts(eating)
            view["allergy_flags"] = rules.allergy_flags(eating, meal, settings)
        if viewer.organiser:
            view["people"] = [{"member_id": e.member_id, "name": record.member(e.member_id).name,
                               "diet": e.diet, "allergies": list(e.allergies)}
                              for e in eating if not e.is_guest]
        return view

    def _answer_by(self, meal: Meal, member: Member) -> datetime | None:
        """From when this member's answer about the meal is refused: the start of the meal's date on
        the member's calendar (their own zone, else the club's), so the day before has ended.
        None when the setting is off or the meal has no date."""
        if not self.office.settings.meals.answers_close_day_before or not meal.date:
            return None
        zone = zone_of(member, self.office.settings.zone)
        day = date.fromisoformat(meal.date)
        return datetime(day.year, day.month, day.day, tzinfo=zone).astimezone(timezone.utc)

    @staticmethod
    def _name_for(record, member_id: int | None, viewer: Member) -> str | None:
        if member_id is None:
            return None
        member = record.member(member_id)
        if member is None:
            return "Former member"
        return member.name if viewer.organiser else member.short_name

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
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            eating = body.get("eating")
            if not isinstance(eating, bool):
                raise bad_request("Please say whether you are eating, true or false.")
            target = member
            override = False
            if "member_id" in body:
                named = read.member_or_none(body, "member_id")
                if named is None:
                    raise bad_request("A member must be given by member number.")
                override = member.organiser
                if named != member.id:
                    if not member.organiser:
                        raise organisers_only()
                    target = places.record.member(named)
                    if target is None:
                        raise not_found("member")
            if not trip.is_going(target.id):
                raise Refusal(409, "Only a member who is going on the trip can say whether they are eating.",
                              "not_going")
            if not override:
                closes = self._answer_by(meal, member)
                if closes is not None and places.now >= closes:
                    raise Refusal(409, "Answers for that meal closed at the end of the day before it.",
                                  "answers_closed")
            if eating and target.id in meal.skipped:
                meal.skipped.remove(target.id)
            elif not eating and target.id not in meal.skipped:
                meal.skipped.append(target.id)
            return {"eating": eating}

    # ----- volunteering ------------------------------------------------------------------------

    def volunteer(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            role = body.get("role")
            if role not in ROLE_KEYS:
                raise bad_request("The role must be cook or shopper.", "role_bad")
            take = body.get("volunteer", True)
            if not isinstance(take, bool):
                raise bad_request("Please say whether you are volunteering, true or false.")
            if trip.cancelled:
                raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
            if trip.has_started(places.now):
                raise Refusal(409, "That trip has already started.", "trip_started")
            if not trip.is_going(member.id):
                raise Refusal(409, f"Only a member who is going on the trip can be its {role}.", "not_going")
            holder = getattr(meal, role)
            if holder is not None and holder != member.id:
                raise Refusal(409, f"Someone else is already the {role} for that meal.", f"{role}_taken")
            if take:
                setattr(meal, role, member.id)
                if role == "cook" and holder != member.id:
                    self._brief_cook(places, trip, meal)
            elif holder == member.id:
                setattr(meal, role, None)
            return {"role": role, "volunteer": take, "cook": meal.cook, "shopper": meal.shopper}

    def brief(self, caller: Caller, trip_id: int, meal_id: int) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            if not member.organiser and member.id != meal.cook:
                raise Refusal(403, "Only an organiser or the cook can ask for the cook's brief.", "not_cook")
            if meal.cook is None:
                raise Refusal(409, "That meal has no cook yet.", "no_cook")
            self._brief_cook(places, trip, meal)
            return {}

    def _brief_cook(self, places: TripPlaces, trip: Trip, meal: Meal) -> None:
        """Mail the cook the headcount, the diet numbers and the allergy words; never who has what."""
        eating = rules.eaters(places.record, trip, meal)
        counts = rules.diet_counts(eating)
        allergies = sorted({a.strip().lower() for person in eating for a in person.allergies if a.strip()})
        details = {"meal_name": meal.name, "eating": len(eating),
                   "diets": "\n".join(f"{diet}: {counts[diet]}" for diet in sorted(counts)),
                   "allergies": ", ".join(allergies) if allergies else "none"}
        places.notices.append(Notice(words.COOK_BRIEF, meal.cook, trip.id, details))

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
            earlier = plan.shopped.cost_id if plan.shopped else None
            reply = {}
            if body.get("amount") is not None:
                places.record.meal_plans.setdefault(trip.id, plan)
                earlier = self.office._budget(places).record_shopping(trip, who, body, earlier)
                reply = {"cost_id": earlier}
            plan.shopped = Shopped(_when(places), who.id, bought, cost_id=earlier)
            self.office._log(places, who, "marked the shopping done", trip=trip)
            return reply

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


def _when(places: TripPlaces) -> str:
    from .clock import write_time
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

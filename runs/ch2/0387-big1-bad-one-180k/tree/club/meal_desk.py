"""The meal planner's door: the calls for meals, diets, skips and shopping.

It borrows the club office's one lock and its way of knowing who is asking, so a meal change
is saved, logged and followed by the due work in the same way as any other change. The rules
themselves are in `meal_rules`, the reading of requests in `meal_input`.
"""

from __future__ import annotations

from datetime import date, timedelta
from fractions import Fraction
from math import ceil

from . import checks
from . import meal_input as read
from . import meal_rules as rules
from . import meal_words as words
from .notices import Notice
from .records import Diet, Meal, Shopped, TripMeals
from .meal_settings import NO_DIET
from .office import Caller, ClubOffice
from .trip_views import TripPlaces
from .zones import start_of_day
from .records import Member, Trip
from .records import Refusal, bad_request, not_found, organisers_only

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
            ("POST", r"/trips/(\d+)/meals/(\d+)/volunteer", lambda caller, body, query, trip_id, meal_id: self.volunteer(caller, trip_id, meal_id, body)),
            ("POST", r"/trips/(\d+)/meals/(\d+)/brief", lambda caller, body, query, trip_id, meal_id: self.brief(caller, trip_id, meal_id)),
            ("DELETE", r"/trips/(\d+)/meals/(\d+)", lambda caller, body, query, trip_id, meal_id: self.remove_meal(caller, trip_id, meal_id)),
            ("POST", r"/trips/(\d+)/meals/(\d+)/attendance", lambda caller, body, query, trip_id, meal_id: self.set_attendance(caller, trip_id, meal_id, body)),
            ("GET", r"/trips/(\d+)/shopping", lambda caller, body, query, trip_id: self.shopping(caller, trip_id)),
            ("POST", r"/trips/(\d+)/shopping/done", lambda caller, body, query, trip_id: self.shopping_done(caller, trip_id, body)),
            ("GET", r"/trips/(\d+)/shopping/print", lambda caller, body, query, trip_id: self.print_sheet(caller, trip_id)),
        ]

    # ----- diets ---------------------------------------------------------------------------

    def set_diet(self, caller: Caller, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._member_or_guest(places, caller)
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
            member = self.office._member_or_guest(places, caller)
            return (places.record.diets.get(member.id) or Diet()).to_dict()

    # ----- the plan --------------------------------------------------------------

    def add_meal(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            if trip.cancelled:
                raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
            hours = self.office.settings.meals.lock_hours
            if places.now >= trip.starts_at - timedelta(hours=hours):
                raise Refusal(409, "The meal plan is locked now because the trip is close, so meals "
                                   "and ingredients can no longer change.", "meals_locked")
            settings = self.office.settings.meals
            meal_id = self._plan(places, trip).next_id
            meal = Meal(meal_id, checks.text(body, "name", "meal name") or "", read.kind(body, settings),
                        read.ingredients(body.get("ingredients", []), settings),
                        read.variants(body.get("variants", {}), settings),
                        date=read.meal_date(body.get("date")))
            if not meal.name:
                raise bad_request("Please give the meal a name.")
            going = [b.member_id for b in trip.going]
            for role in ("cook", "shopper"):
                if role not in body:
                    continue
                holder = read.member_or_none(body, role)
                if holder is not None and holder not in going:
                    raise Refusal(409, f"The {role} must be a member who is going on the trip.", f"{role}_not_going")
                setattr(meal, role, holder)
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
            # everything is read and checked first, so a refused change changes nothing
            name = (checks.text(body, "name", "meal name") or meal.name) if "name" in body else meal.name
            kind = read.kind(body, settings) if "kind" in body else meal.kind
            ingredients = read.ingredients(body["ingredients"], settings) if "ingredients" in body else meal.ingredients
            variants = read.variants(body["variants"], settings) if "variants" in body else meal.variants
            day = read.meal_date(body["date"]) if "date" in body else meal.date
            holders = self._read_roles(trip, body)
            moved = meal.date is not None and day is not None and day != meal.date
            meal.name, meal.kind, meal.ingredients, meal.variants, meal.date = name, kind, ingredients, variants, day
            if moved:
                self._tell_meal_moved(places, trip, meal)
            for role, holder in holders.items():
                setattr(meal, role, holder)
            self.office._log(places, organiser, "changed a meal in the meal plan", trip=trip)
            return {}

    def _tell_meal_moved(self, places: TripPlaces, trip: Trip, meal: Meal) -> None:
        """People going are told the meal is on another day; those who said they would skip it are
        counted in again, since they answered for another day."""
        again = set(meal.skipped)
        meal.skipped = []
        new_date = date.fromisoformat(meal.date)
        written = f"{new_date:%A} {new_date.day} {new_date:%B %Y}"
        for booking in trip.going:
            line = "\n\nPlease tell us again if you will not eat it." if booking.member_id in again else ""
            places.notices.append(Notice(words.MOVED, booking.member_id, trip.id,
                                         {"meal_name": meal.name, "new_date": written, "again": line}))

    def volunteer(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        """A member going on the trip takes a cook's or shopper's job, or gives it up."""
        with self.office._work() as places:
            member = self.office._member_or_guest(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            role = body.get("role")
            if role not in ROLE_KEYS:
                raise bad_request("The role must be cook or shopper.")
            taking = body.get("volunteer", True)
            if not isinstance(taking, bool):
                raise bad_request("Please say whether you volunteer, true or false.")
            if trip.cancelled:
                raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
            if trip.has_started(places.now):
                raise Refusal(409, "That trip has already started.", "trip_started")
            if not any(booking.member_id == member.id for booking in trip.going):
                raise Refusal(409, "Only a member who is going on the trip can take a job.", "not_going")
            holder = getattr(meal, role)
            if taking:
                if holder is not None and holder != member.id:
                    raise Refusal(409, f"Someone else is already the {role} for this meal.", "role_taken")
                setattr(meal, role, member.id)
                if role == "cook" and holder != member.id:
                    self._send_brief(places, trip, meal)
            elif holder == member.id:
                setattr(meal, role, None)
            return {}

    def brief(self, caller: Caller, trip_id: int, meal_id: int) -> dict:
        """Mail the cook the numbers they need: headcount, diets and allergy words, never who."""
        with self.office._work() as places:
            asker = self.office._member_or_guest(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            if not (asker.organiser or asker.id == meal.cook):
                raise Refusal(403, "Only an organiser or the cook can ask for this.", "not_the_cook")
            if meal.cook is None:
                raise Refusal(409, "This meal has no cook yet.", "no_cook")
            self._send_brief(places, trip, meal)
            return {}

    def _send_brief(self, places: TripPlaces, trip: Trip, meal: Meal) -> None:
        eating = rules.eaters(places.record, trip, meal)
        diets = rules.allergy_counts(eating)
        allergies = sorted({word for person in eating for word in person.allergies})
        places.notices.append(Notice(words.COOK_BRIEF, meal.cook, trip.id, {
            "meal_name": meal.name, "eating": len(eating),
            "diet_lines": "\n".join(f"{diet}: {count}" for diet, count in sorted(diets.items())),
            "allergies": ", ".join(allergies) if allergies else "none"}))

    def remove_meal(self, caller: Caller, trip_id: int, meal_id: int) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            meal = (places.record.meal_plans.get(trip.id) or TripMeals()).meal(meal_id)
            if meal is None:
                raise Refusal(404, "We could not find that meal.", "meal_not_found")
            if trip.cancelled:
                raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
            hours = self.office.settings.meals.lock_hours
            if places.now >= trip.starts_at - timedelta(hours=hours):
                raise Refusal(409, "The meal plan is locked now because the trip is close, so meals "
                                   "and ingredients can no longer change.", "meals_locked")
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

    def _read_roles(self, trip: Trip, body: dict) -> dict:
        holders = {}
        for role in ROLE_KEYS:
            if role not in body:
                continue
            holder = read.member_or_none(body, role)
            if holder is not None and holder not in [b.member_id for b in trip.going]:
                raise Refusal(409, f"The {role} must be a member who is going on the trip.", f"{role}_not_going")
            holders[role] = holder
        return holders

    # ----- reading -----------------------------------------------------------------------------

    def list_meals(self, caller: Caller, trip_id: int, query: dict | None = None) -> dict:
        with self.office._work() as places:
            viewer = self.office._member_or_guest(places, caller)
            trip = self.office._trip(trip_id)
            plan = places.record.meal_plans.get(trip.id) or TripMeals()
            meals = list(plan.meals)
            wanted = (query or {}).get("date")
            if wanted:
                day = read.meal_date(wanted[0], "date to look for")
                meals = [meal for meal in meals if meal.date == day]
            return {"meals": [self._view(places, trip, meal, viewer) for meal in dated_first(meals)]}

    def _view(self, places: TripPlaces, trip: Trip, meal: Meal, viewer: Member) -> dict:
        record = places.record
        settings = self.office.settings.meals
        eating = rules.eaters(record, trip, meal)
        view = {"id": meal.id, "name": meal.name, "kind": meal.kind, "date": meal.date, "cook": meal.cook, "shopper": meal.shopper,
                "cook_name": self._name_of(meal.cook, viewer), "shopper_name": self._name_of(meal.shopper, viewer),
                "ingredients": [i.to_dict() for i in meal.ingredients],
                "variants": {diet: [i.to_dict() for i in items] for diet, items in meal.variants.items()},
                "headcount": len(eating)}
        if viewer.id in {b.member_id for b in trip.going}:
            view["eating"] = viewer.id not in meal.skipped
            closes = self._answer_by(places, meal, viewer)
            view["answer_by"] = None if closes is None else closes.strftime("%Y-%m-%dT%H:%M:%SZ")
        if viewer.organiser or viewer.id == meal.cook:
            view["diets"] = rules.allergy_counts(eating)
            view["allergy_flags"] = rules.allergy_flags(eating, meal, settings)
        if viewer.organiser:
            view["people"] = [{"member_id": e.member_id, "name": record.member(e.member_id).name,
                               "diet": e.diet, "allergies": list(e.allergies)}
                              for e in eating if not e.is_guest]
        return view

    def _name_of(self, member_id: int | None, viewer: Member) -> str | None:
        if member_id is None:
            return None
        member = self.office.record.member(member_id)
        if member is None:
            return "Former member"
        return member.name if viewer.organiser else member.short_name

    def _plan(self, places: TripPlaces, trip: Trip) -> TripMeals:
        return places.record.meal_plans.setdefault(trip.id, TripMeals())

    def _meal(self, places: TripPlaces, trip: Trip, meal_id: int) -> Meal:
        meal = (places.record.meal_plans.get(trip.id) or TripMeals()).meal(meal_id)
        if meal is None:
            raise Refusal(404, "We could not find that meal.", "meal_not_found")
        return meal

    # ----- skipping a meal ---------------------------------------------------------------------

    def _answer_by(self, places: TripPlaces, meal: Meal, member: Member):
        """The moment after which this member's answer is refused: the end of the day before the meal's
        date where they are. None when the setting is off or the meal has no date."""
        if not self.office.settings.meal_answers_close_day_before or not meal.date:
            return None
        return start_of_day(date.fromisoformat(meal.date), member, places.settings)

    def set_attendance(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._member_or_guest(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            eating = body.get("eating")
            if not isinstance(eating, bool):
                raise bad_request("Please say whether you are eating, true or false.")
            named = body.get("member_id")
            if named is not None and named != member.id:
                if isinstance(named, bool) or not isinstance(named, int):
                    raise bad_request("The member must be given by their member number.", "member_id_bad")
                if not member.organiser:
                    raise Refusal(403, "You can only say whether you yourself are eating.", "not_your_meal")
                found = places.record.member(named)
                if found is None or not found.active:
                    raise Refusal(404, "We could not find that member.", "member_not_found")
                acting_for = found
            else:
                acting_for = member
            if not any(booking.member_id == acting_for.id for booking in trip.going):
                raise Refusal(409, "Only a member who is going on the trip can say whether they are eating.",
                              "not_going")
            if acting_for is member:
                closes = self._answer_by(places, meal, member)
                if closes is not None and places.now > closes:
                    raise Refusal(409, "It is too late to change your answer for this meal; it closed at the "
                                       "end of the day before.", "answers_closed")
            member = acting_for
            if eating and member.id in meal.skipped:
                meal.skipped.remove(member.id)
            elif not eating and member.id not in meal.skipped:
                meal.skipped.append(member.id)
            return {"eating": eating}

    # ----- shopping --------------------------------------------------------------------

    def shopping(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            trip, plan = self._shopping_access(places, caller, trip_id)
            needs = rules.shopping_needs(places.record, trip, plan, self.office.settings.meals)
            shopped = plan.shopped
            headcount = 0
            for booking in trip.going:
                headcount += 2 if booking.guest_name else 1
            reply = {"items": rules.lines(needs), "headcount": headcount, "shopped": shopped is not None}
            if getattr(self.office.settings.meals, "show_costs", False):
                reply["cost_per_head_pence"] = rules.cost_per_head(places.record, trip, plan)
                reply["by_meal"] = rules.shopping_by_meal(places.record, trip, plan, self.office.settings.meals)
            if shopped is not None:
                reply["bought"] = _missing_lines(shopped, needs)
                reply["top_up"] = rules.lines(rules.top_up(needs, shopped.bought))
            return reply

    def shopping_done(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            trip, plan = self._shopping_access(places, caller, trip_id)
            who = self.office._member_or_guest(places, caller)
            plan = self._plan(places, trip)
            needs = rules.shopping_needs(places.record, trip, plan, self.office.settings.meals)
            bought = {key: line["quantity"] for key, line in needs.items()}
            if "bought" in body:
                bought = _read_bought(body["bought"])
            amount = body.get("amount")
            cost_id = None
            if amount is not None:
                cost_id = self.office.record_shopping(places, trip, who, amount, plan.shopping_cost_id)
                plan.shopping_cost_id = cost_id
            plan.shopped = Shopped(_when(places), who.id, bought)
            self.office._log(places, who, "marked the shopping done", trip=trip)
            return {} if cost_id is None else {"cost_id": cost_id}

    def print_sheet(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            who = self.office._member_or_guest(places, caller)
            trip = self.office._trip(trip_id)
            plan = places.record.meal_plans.get(trip.id) or TripMeals()
            if not who.organiser and not any(meal.shopper == who.id for meal in plan.meals):
                raise Refusal(403, "Only an organiser can do that.", "organiser_only")
            settings = self.office.settings.meals
            totals: dict[str, Fraction] = {}
            names: dict[str, tuple[str, str]] = {}
            for meal in plan.meals:
                for person in rules.eaters(places.record, trip, meal):
                    for ingredient in rules.ingredients_for(meal, person.diet, settings):
                        totals[ingredient.key] = totals.get(ingredient.key, Fraction(0)) + Fraction(str(ingredient.per_person))
                        names.setdefault(ingredient.key, (ingredient.item.strip().lower(), ingredient.unit))
            needs = {}
            for key, total in sorted(totals.items(), key=lambda pair: pair[0]):
                if total > 0:
                    step = Fraction(str(settings.steps[names[key][1]]))
                    quantity = ceil(total / step) * step
                    needs[key] = {"item": names[key][0], "unit": names[key][1],
                                  "quantity": int(quantity) if quantity.denominator == 1 else float(quantity)}
            lines = "\n".join(f"{line['item']}: {line['quantity']} {line['unit']}" for line in rules.lines(needs))
            _, text = self.office.post.wording.write(
                words.SHEET, {"trip_title": trip.title, "going": sum(b.seats for b in trip.going), "lines": lines})
            return {"text": text.strip("\n")}

    def _shopping_access(self, places: TripPlaces, caller: Caller, trip_id: int) -> tuple[Trip, TripMeals]:
        who = self.office._member_or_guest(places, caller)
        trip = self.office._trip(trip_id)
        plan = places.record.meal_plans.get(trip.id) or TripMeals()
        if not who.organiser and not any(meal.shopper == who.id for meal in plan.meals):
            raise Refusal(403, "Only an organiser can do that.", "organiser_only")
        return trip, plan


def _when(places: TripPlaces) -> str:
    from datetime import timezone
    return places.now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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


def _missing_lines(shopped: Shopped, needs: dict) -> list[dict]:
    lines = []
    for key, quantity in sorted(shopped.bought.items()):
        item, unit = key.rsplit("|", 1)
        lines.append({"item": item, "quantity": quantity, "unit": unit})
    return lines


def dated_first(meals: list) -> list:
    """Meals with a date in date order, then the undated ones, each keeping the order they were added."""
    dated = sorted((meal for meal in meals if meal.date), key=lambda meal: meal.date)  # stable
    return dated + [meal for meal in meals if not meal.date]

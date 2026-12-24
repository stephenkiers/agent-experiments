"""The meal planner's door: the calls for meals, diets, skips and shopping.

It borrows the club office's one lock and its way of knowing who is asking, so a meal change
is saved, logged and followed by the due work in the same way as any other change. The rules
themselves are in `meal_rules`, the reading of requests in `meal_input`.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from fractions import Fraction
from math import ceil

from . import checks
from . import meal_input as read
from . import meal_rules as rules
from . import meal_words as words
from .records import Diet, Meal, Shopped, TripMeals
from .meal_settings import NO_DIET
from .notices import Notice
from .office import Caller, ClubOffice
from .trip_views import TripPlaces
from .records import Member, Trip
from .records import write_time
from .records import Refusal, bad_request, not_found, organisers_only

PLAN_KEYS = ("name", "date", "kind", "ingredients", "variants")
ROLE_KEYS = ("cook", "shopper")
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December")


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
            when = read.day(body.get("date"))
            meal_id = self._plan(places, trip).next_id
            meal = Meal(meal_id, checks.text(body, "name", "meal name") or "", read.kind(body, settings),
                        read.ingredients(body.get("ingredients", []), settings),
                        read.variants(body.get("variants", {}), settings), date=when)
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
            when = read.day(body["date"]) if "date" in body else None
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
                before = meal.date
                meal.date = when
                if before is not None and when is not None and when != before:
                    self._moved(places, trip, meal, when)
            self.office._log(places, organiser, "changed a meal in the meal plan", trip=trip)
            return {}

    def _moved(self, places: TripPlaces, trip: Trip, meal: Meal, when: str) -> None:
        """A meal went to another day: those who skipped it eat again, and everyone going is told."""
        again = set(meal.skipped)
        meal.skipped = []
        day = datetime.fromisoformat(when).date()
        new_date = f"{DAYS[day.weekday()]} {day.day} {MONTHS[day.month - 1]} {day.year}"
        for member_id in dict.fromkeys(b.member_id for b in trip.going):
            member = places.record.member(member_id)
            if member is None or not member.active:
                continue
            line = "\nPlease tell us again if you will not eat it.\n" if member_id in again else ""
            places.notices.append(Notice(words.MOVED, member_id, trip.id,
                                         {"meal_name": meal.name, "new_date": new_date, "again": line}))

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

    def _set_roles(self, places: TripPlaces, trip: Trip, meal: Meal, body: dict) -> None:
        for role in ROLE_KEYS:
            if role not in body:
                continue
            holder = read.member_or_none(body, role)
            if holder is not None and holder not in [b.member_id for b in trip.going]:
                raise Refusal(409, f"The {role} must be a member who is going on the trip.", f"{role}_not_going")
            setattr(meal, role, holder)

    # ----- reading -----------------------------------------------------------------------------

    def list_meals(self, caller: Caller, trip_id: int, query: dict | None = None) -> dict:
        wanted = None
        if query and query.get("date"):
            wanted = read.day(query["date"][0])
        with self.office._work() as places:
            viewer = self.office._member_or_guest(places, caller)
            trip = self.office._trip(trip_id)
            return {"meals": [self._view(places, trip, meal, viewer)
                              for meal in self.meals_in_order(places, trip, wanted)]}

    @staticmethod
    def meals_in_order(places: TripPlaces, trip: Trip, wanted=None) -> list[Meal]:
        plan = places.record.meal_plans.get(trip.id) or TripMeals()
        meals = [m for m in plan.meals if wanted is None or m.date == wanted]
        meals.sort(key=lambda m: (m.date is None, m.date or ""))   # stable: added order within a day
        return meals

    def _view(self, places: TripPlaces, trip: Trip, meal: Meal, viewer: Member) -> dict:
        record = places.record
        settings = self.office.settings.meals
        eating = []
        for booking in trip.going:
            if booking.member_id in meal.skipped:
                continue
            own = record.diets.get(booking.member_id) or Diet()
            eating.append(rules.Eater(booking.member_id, own.diet, tuple(own.allergies)))
            if booking.guest_name:
                eating.append(rules.guest_eater(booking))
        view = {"id": meal.id, "name": meal.name, "kind": meal.kind, "date": meal.date, "cook": meal.cook, "shopper": meal.shopper,
                "cook_name": self._who(record, meal.cook, viewer),
                "shopper_name": self._who(record, meal.shopper, viewer),
                "ingredients": [i.to_dict() for i in meal.ingredients],
                "variants": {diet: [i.to_dict() for i in items] for diet, items in meal.variants.items()},
                "headcount": len(eating)}
        if viewer.id in {b.member_id for b in trip.going}:
            view["eating"] = viewer.id not in meal.skipped
            closes = self._answers_close_at(meal)
            view["answer_by"] = write_time(closes) if closes is not None else None
        if viewer.organiser or viewer.id == meal.cook:
            view["diets"] = rules.allergy_counts(eating)
            view["allergy_flags"] = rules.allergy_flags(eating, meal, settings)
        if viewer.organiser:
            view["people"] = [{"member_id": e.member_id, "name": record.member(e.member_id).name,
                               "diet": e.diet, "allergies": list(e.allergies)}
                              for e in eating if not e.is_guest]
        return view

    @staticmethod
    def _who(record, member_id: int | None, viewer: Member) -> str | None:
        """The name of whoever holds a job: in full for an organiser, short for anyone else."""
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
            raise Refusal(404, "We could not find that meal.", "meal_not_found")
        return meal

    # ----- taking a job ------------------------------------------------------------------------

    def volunteer(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._member_or_guest(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            role = body.get("role")
            if not isinstance(role, str) or role not in ROLE_KEYS:
                raise bad_request("The role must be cook or shopper.")
            take = body.get("volunteer", True)
            if not isinstance(take, bool):
                raise bad_request("Please say whether you volunteer, true or false.")
            if trip.cancelled:
                raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
            if trip.has_started(places.now):
                raise Refusal(409, "That trip has started, so jobs can no longer be taken or given up.",
                              "trip_started")
            if not any(b.member_id == member.id for b in trip.going):
                raise Refusal(409, "Only a member who is going on the trip can take a job.", "not_going")
            holder = getattr(meal, role)
            if take:
                if holder is not None and holder != member.id:
                    raise Refusal(409, f"Someone else is already the {role} for this meal.", "role_taken")
                setattr(meal, role, member.id)
                if role == "cook" and holder != member.id:
                    self._brief_cook(places, trip, meal)
            elif holder == member.id:
                setattr(meal, role, None)
            return {"role": role, "volunteer": take, "holder": getattr(meal, role)}

    def brief(self, caller: Caller, trip_id: int, meal_id: int) -> dict:
        with self.office._work() as places:
            member = self.office._member_or_guest(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            if not member.organiser and member.id != meal.cook:
                raise Refusal(403, "Only an organiser or the cook can ask for the cook's brief.", "organiser_only")
            if meal.cook is None:
                raise Refusal(409, "This meal has no cook to send a brief to.", "no_cook")
            if trip.cancelled:
                raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
            self._brief_cook(places, trip, meal)
            return {}

    def _brief_cook(self, places: TripPlaces, trip: Trip, meal: Meal) -> None:
        """Tell the cook how many eat, how many of each diet, and which allergies: never who."""
        cook = places.record.member(meal.cook)
        if cook is None or not cook.active:
            return
        eating = rules.eaters(places.record, trip, meal)
        diets = rules.allergy_counts(eating)
        lines = [f"Eating: {len(eating)}"] + [f"{diet}: {diets[diet]}" for diet in sorted(diets)]
        words_ = sorted({a.strip().lower() for e in eating for a in e.allergies if a.strip()})
        lines.append("Allergies: " + (", ".join(words_) if words_ else "none"))
        places.notices.append(Notice(words.COOK, cook.id, trip.id,
                                     {"meal_name": meal.name, "eating_lines": "\n".join(lines)}))

    def _answers_close_at(self, meal: Meal) -> datetime | None:
        """When members' answers stop being taken: the start of the meal's day, club time."""
        if not self.office.settings.meals.answers_close_day_before or meal.date is None:
            return None
        zone = self.office.settings.zone
        day = datetime.fromisoformat(meal.date).date()
        return datetime.combine(day, time.min, tzinfo=zone).astimezone(timezone.utc)

    # ----- skipping a meal ---------------------------------------------------------------------

    def set_attendance(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._member_or_guest(places, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(places, trip, meal_id)
            eating = body.get("eating")
            if not isinstance(eating, bool):
                raise bad_request("Please say whether you are eating, true or false.")
            subject = member
            if "member_id" in body:
                named = body["member_id"]
                if isinstance(named, bool) or not isinstance(named, int):
                    raise bad_request("The member must be given as a member number.")
                if named != member.id:
                    if not member.organiser:
                        raise Refusal(403, "Only an organiser can answer for another member.", "organiser_only")
                    subject = places.record.member(named)
                    if subject is None:
                        raise Refusal(404, "We could not find that member.", "member_not_found")
            if not any(booking.member_id == subject.id for booking in trip.going):
                raise Refusal(409, "Only a member who is going on the trip can say whether they are eating.",
                              "not_going")
            closes = self._answers_close_at(meal)
            if subject is member and closes is not None and places.now >= closes:
                raise Refusal(409, "It is too late to change your answer for this meal, "
                                   "because answers closed the day before.", "meal_answers_closed")
            if eating and subject.id in meal.skipped:
                meal.skipped.remove(subject.id)
            elif not eating and subject.id not in meal.skipped:
                meal.skipped.append(subject.id)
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
            needs = rules.shopping_needs(places.record, trip, plan, self.office.settings.meals)
            bought = {key: line["quantity"] for key, line in needs.items()}
            if "bought" in body:
                bought = _read_bought(body["bought"])
            cost_id = None
            if "amount" in body:
                # first, so that a refused amount leaves the shopping not done
                before = plan.shopped.cost_id if plan.shopped else None
                cost_id = self.office._budget(places).record_shopping_cost(trip, who, body, before)
            elif plan.shopped:
                cost_id = plan.shopped.cost_id
            plan.shopped = Shopped(_when(places), who.id, bought, cost_id=cost_id)
            self.office._log(places, who, "marked the shopping done", trip=trip)
            return {} if "amount" not in body else {"cost_id": cost_id}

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

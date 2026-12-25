"""The meal planner's door: the calls for meals, diets, skips and shopping.

It borrows the club office's one lock and its way of knowing who is asking, so a meal change
is saved, logged and followed by the due work in the same way as any other change. Who
eats and what to buy is decided in one place, `tariffs.eaters`; the reading of requests is in `meal_input`.
"""

from __future__ import annotations

from datetime import timedelta

from . import checks
from . import meal_input as read
from . import tariffs
from . import meal_words as words
from .meal_records import Diet, Meal, Shopped, TripMeals
from .office import Caller, ClubOffice
from .core import DayBook
from .records import Member, Trip
from .refusals import Refusal, bad_request, not_found, organisers_only

PLAN_KEYS = ("name", "kind", "ingredients", "variants")
ROLE_KEYS = ("cook", "shopper")


class MealDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def routes(self) -> list[tuple[str, str, object]]:
        return [
            ("PUT", r"/diet", lambda caller, body, query: self.set_diet(caller, body)),
            ("GET", r"/diet", lambda caller, body, query: self.show_diet(caller)),
            ("POST", r"/trips/(\d+)/meals", lambda caller, body, query, trip_id: (201, self.add_meal(caller, trip_id, body))),
            ("GET", r"/trips/(\d+)/meals", lambda caller, body, query, trip_id: self.list_meals(caller, trip_id)),
            ("PATCH", r"/trips/(\d+)/meals/(\d+)", lambda caller, body, query, trip_id, meal_id: self.change_meal(caller, trip_id, meal_id, body)),
            ("DELETE", r"/trips/(\d+)/meals/(\d+)", lambda caller, body, query, trip_id, meal_id: self.remove_meal(caller, trip_id, meal_id)),
            ("POST", r"/trips/(\d+)/meals/(\d+)/attendance", lambda caller, body, query, trip_id, meal_id: self.set_attendance(caller, trip_id, meal_id, body)),
            ("GET", r"/trips/(\d+)/shopping", lambda caller, body, query, trip_id: self.shopping(caller, trip_id)),
            ("POST", r"/trips/(\d+)/shopping/done", lambda caller, body, query, trip_id: self.shopping_done(caller, trip_id, body)),
            ("GET", r"/trips/(\d+)/shopping/print", lambda caller, body, query, trip_id: self.print_sheet(caller, trip_id)),
        ]

    # ----- diets ---------------------------------------------------------------------------

    def set_diet(self, caller: Caller, body: dict) -> dict:
        with self.office._work() as book:
            member = self.office._who(book, caller)
            current = book.record.diets.get(member.id) or Diet()
            diet = current.diet
            if "diet" in body:
                diet = (checks.text(body, "diet", "diet") or "").lower()
                if diet not in self.office.settings.meals.known_diets():
                    raise bad_request("That diet is not one the club plans meals for.")
            allergies = read.words(body["allergies"], "allergies") if "allergies" in body else current.allergies
            notes = (checks.text(body, "notes", "notes", required=False) if "notes" in body else current.notes) or ""
            book.record.diets[member.id] = Diet(diet, allergies, notes)
            return {}

    def show_diet(self, caller: Caller) -> dict:
        with self.office._work() as book:
            member = self.office._who(book, caller)
            return (book.record.diets.get(member.id) or Diet()).to_dict()

    # ----- the plan --------------------------------------------------------------

    def add_meal(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as book:
            organiser = self.office._organiser(book, caller)
            trip = self.office._trip(trip_id)
            self._plan_may_change(trip, book)
            settings = self.office.settings.meals
            meal_id = self._plan(book, trip).next_id
            meal = Meal(meal_id, checks.text(body, "name", "meal name") or "", read.kind(body, settings),
                        read.ingredients(body.get("ingredients", []), settings),
                        read.variants(body.get("variants", {}), settings))
            if not meal.name:
                raise bad_request("Please give the meal a name.")
            self._set_roles(book, trip, meal, body)
            plan = self._plan(book, trip)
            plan.meals.append(meal)
            plan.next_id += 1
            self.office._log(book, organiser, "added a meal to the meal plan", trip=trip)
            return {"id": meal.id}

    def change_meal(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self.office._work() as book:
            organiser = self.office._organiser(book, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(book, trip, meal_id)
            if any(key in body for key in PLAN_KEYS) or not any(key in body for key in ROLE_KEYS):
                self._plan_may_change(trip, book)  # who cooks and shops may still change after the lock
            elif trip.cancelled:
                raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
            settings = self.office.settings.meals
            if "name" in body:
                meal.name = checks.text(body, "name", "meal name") or meal.name
            if "kind" in body:
                meal.kind = read.kind(body, settings)
            if "ingredients" in body:
                meal.ingredients = read.ingredients(body["ingredients"], settings)
            if "variants" in body:
                meal.variants = read.variants(body["variants"], settings)
            self._set_roles(book, trip, meal, body)
            self.office._log(book, organiser, "changed a meal in the meal plan", trip=trip)
            return {}

    def remove_meal(self, caller: Caller, trip_id: int, meal_id: int) -> dict:
        with self.office._work() as book:
            organiser = self.office._organiser(book, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(book, trip, meal_id)
            self._plan_may_change(trip, book)
            self._plan(book, trip).meals.remove(meal)
            self.office._log(book, organiser, "removed a meal from the meal plan", trip=trip)
            return {}

    def _plan_may_change(self, trip: Trip, book: DayBook) -> None:
        if trip.cancelled:
            raise Refusal(409, "That trip is cancelled.", "trip_cancelled")
        hours = self.office.settings.meals.lock_hours
        if book.now >= trip.starts_at - timedelta(hours=hours):
            raise Refusal(409, "The meal plan is locked now because the trip is close, so meals "
                               "and ingredients can no longer change.", "meals_locked")

    def _set_roles(self, book: DayBook, trip: Trip, meal: Meal, body: dict) -> None:
        for role in ROLE_KEYS:
            if role not in body:
                continue
            holder = read.member_or_none(body, role)
            if holder is not None and all(item.member_id != holder for item in trip.going):
                raise Refusal(409, f"The {role} must be a member who is going on the trip.", f"{role}_not_going")
            setattr(meal, role, holder)

    # ----- reading -----------------------------------------------------------------------------

    def list_meals(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as book:
            viewer = self.office._who(book, caller)
            trip = self.office._trip(trip_id)
            plan = book.record.meal_plans.get(trip.id) or TripMeals()
            return {"meals": [self._view(book, trip, meal, viewer) for meal in plan.meals]}

    def _view(self, book: DayBook, trip: Trip, meal: Meal, viewer: Member) -> dict:
        record = book.record
        settings = self.office.settings.meals
        eating = tariffs.price_rows(record, trip, meal)
        view = {"id": meal.id, "name": meal.name, "kind": meal.kind, "cook": meal.cook, "shopper": meal.shopper,
                "ingredients": [i.to_dict() for i in meal.ingredients],
                "variants": {diet: [i.to_dict() for i in items] for diet, items in meal.variants.items()},
                "headcount": 0}
        for item in trip.going:
            if item.member_id == viewer.id:
                view["eating"] = item.member_id not in meal.skipped
            if item.member_id in meal.skipped:
                continue
            view["headcount"] += 1
            if item.guest_name:
                view["headcount"] += 1
        if viewer.organiser or viewer.id == meal.cook:
            view["diets"] = tariffs.tally_prices(eating)
            view["allergy_flags"] = tariffs.rate_flags(eating, meal, settings)
        if viewer.organiser:
            view["people"] = []
            for item in trip.going:
                if item.member_id in meal.skipped:
                    continue
                own = record.diets.get(item.member_id) or Diet()
                view["people"].append({"member_id": item.member_id, "name": record.members[item.member_id].name,
                                       "diet": own.diet, "allergies": list(own.allergies)})
        return view

    def _plan(self, book: DayBook, trip: Trip) -> TripMeals:
        return book.record.meal_plans.setdefault(trip.id, TripMeals())

    def _meal(self, book: DayBook, trip: Trip, meal_id: int) -> Meal:
        meal = (book.record.meal_plans.get(trip.id) or TripMeals()).meal(meal_id)
        if meal is None:
            raise not_found("meal")
        return meal

    # ----- skipping a meal ---------------------------------------------------------------------

    def set_attendance(self, caller: Caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self.office._work() as book:
            member = self.office._who(book, caller)
            trip = self.office._trip(trip_id)
            meal = self._meal(book, trip, meal_id)
            eating = body.get("eating")
            if not isinstance(eating, bool):
                raise bad_request("Please say whether you are eating, true or false.")
            if member.id not in {item.member_id: item for item in trip.going}:
                raise Refusal(409, "Only a member who is going on the trip can say whether they are eating.",
                              "not_going")
            if eating and member.id in meal.skipped:
                meal.skipped.remove(member.id)
            elif not eating and member.id not in meal.skipped:
                meal.skipped.append(member.id)
            return {"eating": eating}

    # ----- shopping --------------------------------------------------------------------

    def shopping(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as book:
            trip, plan = self._shopping_access(book, caller, trip_id)
            needs = tariffs.stock_levels(book.record, trip, plan, self.office.settings.meals)
            shopped = plan.shopped
            counted = len(trip.going)
            for item in trip.going:
                if item.guest_name:
                    counted += 1
            reply = {"items": tariffs.lines(needs), "headcount": counted, "shopped": shopped is not None}
            if shopped is not None:
                reply["bought"] = _bought_lines(shopped, needs)
                reply["top_up"] = tariffs.lines(tariffs.top_up(needs, shopped.bought))
            return reply

    def shopping_done(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as book:
            trip, plan = self._shopping_access(book, caller, trip_id)
            who = self.office._who(book, caller)
            needs = tariffs.stock_levels(book.record, trip, plan, self.office.settings.meals)
            bought = {key: line["quantity"] for key, line in needs.items()}
            if "bought" in body:
                bought = _read_bought(body["bought"])
            plan.shopped = Shopped(_when(book), who.id, bought)
            self.office._log(book, who, "marked the shopping done", trip=trip)
            return {}

    def print_sheet(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as book:
            trip, plan = self._shopping_access(book, caller, trip_id)
            needs = tariffs.stock_levels(book.record, trip, plan, self.office.settings.meals)
            lines = "\n".join(f"{line['item']}: {line['quantity']} {line['unit']}" for line in tariffs.lines(needs))
            _, text = self.office.post.texts.lookup(
                words.SHEET, {"trip_title": trip.title, "going": trip.total(), "lines": lines})
            return {"text": text.strip("\n")}

    def _shopping_access(self, book: DayBook, caller: Caller, trip_id: int) -> tuple[Trip, TripMeals]:
        who = self.office._who(book, caller)
        trip = self.office._trip(trip_id)
        plan = book.record.meal_plans.get(trip.id) or TripMeals()
        if not who.organiser and not any(meal.shopper == who.id for meal in plan.meals):
            raise organisers_only()
        return trip, plan


def _when(book: DayBook) -> str:
    from .clock import write_time
    return write_time(book.now)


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

"""The meals desk: meals, who steps out of them, diets, and shopping, as the web layer calls it.

Every method checks what it was asked before it changes anything, because a refused call is saved
as far as it went. The rules are in `meals.py`.
"""

from __future__ import annotations

from datetime import datetime

from . import checks, meals
from .records import Diet, Meal, Trip
from .refusals import Refusal, bad_request, not_found
from .settings import ClubSettings

_UNSET = object()
CONTENT_KEYS = ("name", "kind", "ingredients", "variants")  # what the lock on meals protects


def _refuse_meal_changes(trip: Trip, settings: ClubSettings, now: datetime) -> None:
    if trip.cancelled:
        raise Refusal(409, "This trip has been cancelled, so its meals cannot be changed.", "trip_cancelled")
    if meals.meal_locked(trip, settings, now):
        raise Refusal(409, f"The meals are fixed {settings.meal_lock_hours:g} hours before the trip, "
                           f"so they cannot be changed now.", "meals_locked")


def _meal(trip: Trip, meal_id: int) -> Meal:
    meal = trip.meal(meal_id)
    if meal is None:
        raise not_found("meal")
    return meal


def _cook_or_shopper(trip: Trip, body: dict, key: str) -> int | None:
    """A cook or shopper must be going on the trip (M9)."""
    member_id = meals.read_role(body, key)
    if member_id is not None and not trip.is_going(member_id):
        raise Refusal(409, f"Only a member who is going on the trip can be the {key}.", f"{key}_not_going")
    return member_id


def _may_shop(trip: Trip, asker_id: int, organiser: bool) -> bool:
    return organiser or any(meal.shopper == asker_id for meal in trip.meals)


class MealsDesk:
    """Mixed into the club office."""

    def list_meals(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            return {"meals": [meals.meal_view(trip, self.record, self.settings, meal, viewer)
                              for meal in trip.meals]}

    def create_meal(self, caller, trip_id: int, body: dict):
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            _refuse_meal_changes(trip, self.settings, places.now)
            values = meals.read_meal(body, self.settings, partial=False)
            cook = _cook_or_shopper(trip, body, "cook") if "cook" in body else None
            shopper = _cook_or_shopper(trip, body, "shopper") if "shopper" in body else None
            meal = Meal(id=trip.next_meal_id, cook=cook, shopper=shopper, **values)
            trip.next_meal_id += 1
            trip.meals.append(meal)
            self._log(places, organiser, "created a meal", trip=trip)
            return 201, {"id": meal.id}

    def change_meal(self, caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            meal = _meal(trip, meal_id)
            if any(key in body for key in CONTENT_KEYS) and meals.meal_locked(trip, self.settings, places.now):
                _refuse_meal_changes(trip, self.settings, places.now)  # the lock still lets roles be named
            values = meals.read_meal(body, self.settings, partial=True)
            cook = _cook_or_shopper(trip, body, "cook") if "cook" in body else _UNSET
            shopper = _cook_or_shopper(trip, body, "shopper") if "shopper" in body else _UNSET
            for key, value in values.items():
                setattr(meal, key, value)
            if cook is not _UNSET:
                meal.cook = cook
            if shopper is not _UNSET:
                meal.shopper = shopper
            self._log(places, organiser, "changed a meal", trip=trip)
            return {}

    def remove_meal(self, caller, trip_id: int, meal_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            meal = _meal(trip, meal_id)
            _refuse_meal_changes(trip, self.settings, places.now)
            trip.meals.remove(meal)
            self._log(places, organiser, "removed a meal", trip=trip)
            return {}

    def step_out_of_meal(self, caller, trip_id: int, meal_id: int, body: dict) -> dict:
        """A going member marks themselves out of a meal, or back in. Their guest follows them."""
        with self._work() as places:
            asker = self._who(places, caller)
            trip = self._trip(trip_id)
            meal = _meal(trip, meal_id)
            if "eating" not in body:
                raise bad_request("Please say whether you are eating: true or false.", "eating_required")
            eating = checks.yes_or_no(body, "eating", "eating choice")
            if not trip.is_going(asker.id):
                raise Refusal(409, "Only people going on the trip can step out of a meal.", "not_going")
            if eating and asker.id in meal.skips:
                meal.skips.remove(asker.id)
            elif not eating and asker.id not in meal.skips:
                meal.skips.append(asker.id)
            return {"eating": eating}

    def set_diet(self, caller, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            values = meals.read_diet(body, self.settings)
            self.record.diets[asker.id] = Diet(values["diet"], values["allergies"], values["notes"])
            return {}

    def get_diet(self, caller) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            diet = self.record.diet_of(asker.id)
            return {"diet": diet.diet, "allergies": list(diet.allergies), "notes": diet.notes}

    def shopping_list(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            self._who(places, caller)
            trip = self._trip(trip_id)
            lines = meals.shopping_lines(trip, self.record, self.settings)
            return {"items": meals.shopping_items(lines, self.settings), "shopped": trip.shopped,
                    "top_up": meals.top_up(trip, lines, self.settings)}

    def shopping_done(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            trip = self._trip(trip_id)
            if not _may_shop(trip, asker.id, asker.organiser):
                raise Refusal(403, "Only an organiser or a shopper can mark the shopping done.", "not_a_shopper")
            lines = meals.shopping_lines(trip, self.record, self.settings)
            # An organiser marks the whole list; a shopper marks the items for their own meals only.
            own_meals = None if asker.organiser else {meal.id for meal in trip.meals if meal.shopper == asker.id}
            bought = meals.mark_shopped(trip, lines, self.settings, own_meals)
            self._log(places, asker, "marked shopping done", trip=trip)
            return {"shopped": True, "bought": meals.shopping_items(bought, self.settings),
                    "top_up": meals.top_up(trip, lines, self.settings)}

    def shopping_sheet(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            trip = self._trip(trip_id)
            if not _may_shop(trip, asker.id, asker.organiser):
                raise Refusal(403, "Only an organiser or a shopper can print the shopping sheet.", "not_a_shopper")
            lines = meals.shopping_lines(trip, self.record, self.settings)
            fields = meals.print_fields(trip, lines, self.settings)
            return {"text": self.post.wording.plain("sheet", fields)}

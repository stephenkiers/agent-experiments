"""The club office's work on food: meals, diets and shopping. Part of `ClubOffice`."""

from __future__ import annotations

from . import checks, meal_checks
from .meal_views import meal_view
from .meals import mark_bought, shoppers, shopping_lines
from .places import TripPlaces
from .records import Meal, Member, Trip
from .refusals import Refusal, not_found

PLAN_FIELDS = ("name", "kind", "ingredients", "variants")
ROLES = ("cook", "shopper")


class MealDesk:
    """Uses the office's `_work`, `_who`, `_organiser`, `_trip` and `_log`.

    Everything in a request is checked before anything is changed.
    """

    # ----- diets ---------------------------------------------------------------------------------

    def show_diet(self, caller) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            return self.record.diet_of(member.id).to_dict()

    def set_diet(self, caller, body: dict) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            self.record.diets[member.id] = meal_checks.diet(body, self.settings)
            return {}

    # ----- meals ---------------------------------------------------------------------------------

    def list_meals(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            return {"meals": [meal_view(trip, meal, viewer, places) for meal in trip.meals]}

    def add_meal(self, caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._food_trip(trip_id)
            self._refuse_if_locked(places, trip)
            meal = Meal(
                id=self.record.last_meal_id + 1,
                name=meal_checks.name(body, "name", "name of the meal"),
                kind=meal_checks.kind(body, self.settings),
                ingredients=meal_checks.ingredients(body.get("ingredients", [])),
                variants=meal_checks.variants(body.get("variants", {}), self.settings),
                **self._roles(trip, body),
            )
            self.record.last_meal_id = meal.id
            trip.meals.append(meal)
            self._log(places, organiser, "added a meal", trip=trip)
            return {"id": meal.id}

    def change_meal(self, caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._food_trip(trip_id)
            meal = self._meal(trip, meal_id)
            if any(key in body for key in PLAN_FIELDS):
                self._refuse_if_locked(places, trip)
            changes = self._roles(trip, body)
            if "name" in body:
                changes["name"] = meal_checks.name(body, "name", "name of the meal")
            if "kind" in body:
                changes["kind"] = meal_checks.kind(body, self.settings)
            if "ingredients" in body:
                changes["ingredients"] = meal_checks.ingredients(body["ingredients"])
            if "variants" in body:
                changes["variants"] = meal_checks.variants(body["variants"], self.settings)
            for key, value in changes.items():
                setattr(meal, key, value)
            self._log(places, organiser, "changed a meal", trip=trip)
            return {}

    def remove_meal(self, caller, trip_id: int, meal_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._food_trip(trip_id)
            meal = self._meal(trip, meal_id)
            self._refuse_if_locked(places, trip)
            trip.meals.remove(meal)
            self._log(places, organiser, "removed a meal", trip=trip)
            return {}

    def set_attendance(self, caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._food_trip(trip_id)
            meal = self._meal(trip, meal_id)
            if "eating" not in body:
                raise Refusal(400, "Please say whether you are eating this meal.", "eating_required")
            eating = checks.yes_or_no(body, "eating", "eating choice")
            if not trip.is_going(member.id):
                raise Refusal(409, "Only people going on the trip can say whether they are eating.", "not_going")
            if eating and member.id in meal.skips:
                meal.skips.remove(member.id)
            elif not eating and member.id not in meal.skips:
                meal.skips.append(member.id)
            return {"eating": eating}

    # ----- shopping ------------------------------------------------------------------------------

    def show_shopping(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            trip = self._trip(trip_id)
            self._shopping_person(places, caller, trip)
            return self._shopping(trip)

    def finish_shopping(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            trip = self._trip(trip_id)
            member = self._shopping_person(places, caller, trip)
            self._food_trip(trip_id)
            mark_bought(self.record, trip, self.settings)
            self._log(places, member, "marked the shopping done", trip=trip)
            return self._shopping(trip)

    def print_shopping(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            trip = self._trip(trip_id)
            self._shopping_person(places, caller, trip)
            lines = "\n".join(f"{line['item']}: {line['quantity']} {line['unit']}"
                              for line in shopping_lines(self.record, trip, self.settings) if line["quantity"])
            return {"text": self.post.wording.sheet(
                {"trip_title": trip.title, "going": trip.places_taken(), "lines": lines})}

    def _shopping(self, trip: Trip) -> dict:
        return {"items": shopping_lines(self.record, trip, self.settings), "shopped": trip.bought is not None}

    def _shopping_person(self, places: TripPlaces, caller, trip: Trip) -> Member:
        member = self._who(places, caller)
        if not member.organiser and member.id not in shoppers(trip):
            raise Refusal(403, "Only an organiser or a shopper for this trip can do that.", "not_shopper")
        return member

    # ----- shared --------------------------------------------------------------------------------

    def _food_trip(self, trip_id: int) -> Trip:
        trip = self._trip(trip_id)
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so its food cannot be changed.", "trip_cancelled")
        return trip

    def _meal(self, trip: Trip, meal_id: int) -> Meal:
        for meal in trip.meals:
            if meal.id == meal_id:
                return meal
        raise not_found("meal")

    def _refuse_if_locked(self, places: TripPlaces, trip: Trip) -> None:
        hours = self.settings.meal_lock_hours
        if (trip.starts_at - places.now).total_seconds() <= hours * 3600:
            raise Refusal(409, f"Meals are fixed from {hours:g} hours before the trip, so this cannot be changed.",
                          "meals_locked")

    def _roles(self, trip: Trip, body: dict) -> dict:
        """The cook and shopper named in the body; null clears one."""
        roles = {}
        for key in ROLES:
            if key not in body:
                continue
            member_id = checks.whole_number(body, key, key, required=False)
            if member_id is not None and not trip.is_going(member_id):
                raise Refusal(409, f"The {key} must be someone going on the trip.", f"{key}_not_going")
            roles[key] = member_id
        return roles

"""The office's desk for food: meals, diets and shopping. Part of `ClubOffice`."""

from __future__ import annotations

from datetime import timedelta

from . import meal_checks
from .catering import line_text, mark_shopped, shopping_lines
from .meal_views import meal_view, shopping_view
from .meals import Meal
from .places import TripPlaces
from .records import Member, Trip
from .refusals import Refusal, bad_request, not_found

PLAN_FIELDS = ("name", "kind", "ingredients", "variants")  # fixed once the meals are locked


class MealDesk:
    """Uses the office's `_work`, `_who`, `_organiser`, `_trip` and `_log`."""

    # ----- meals ---------------------------------------------------------------------------------

    def add_meal(self, caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            self._refuse_cancelled_meals(trip)
            self._refuse_if_locked(places, trip)
            changes = meal_checks.meal_changes(body, self.settings, new=True)
            self._refuse_absent_helpers(trip, changes)
            meal = Meal(self.record.next_meal_id(), **changes)
            self.record.last_meal_id = meal.id
            trip.meals.append(meal)
            self._log(places, organiser, "added a meal", trip=trip)
            return {"id": meal.id}

    def list_meals(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            return {"meals": [meal_view(trip, meal, viewer, places) for meal in trip.meals]}

    def change_meal(self, caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            meal = self._meal(trip, meal_id)
            self._refuse_cancelled_meals(trip)
            if any(key in body for key in PLAN_FIELDS):
                self._refuse_if_locked(places, trip)
            changes = meal_checks.meal_changes(body, self.settings, new=False)
            self._refuse_absent_helpers(trip, changes)
            for key, value in changes.items():
                setattr(meal, key, value)
            self._log(places, organiser, "changed a meal", trip=trip)
            return {}

    def remove_meal(self, caller, trip_id: int, meal_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            meal = self._meal(trip, meal_id)
            self._refuse_cancelled_meals(trip)
            self._refuse_if_locked(places, trip)
            trip.meals.remove(meal)
            self._log(places, organiser, "removed a meal", trip=trip)
            return {}

    def set_attendance(self, caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            trip = self._trip(trip_id)
            meal = self._meal(trip, meal_id)
            eating = body.get("eating")
            if not isinstance(eating, bool):
                raise bad_request("Please say whether you are eating: true or false.", "eating_bad")
            self._refuse_cancelled_meals(trip)
            if not trip.is_going(member.id):
                raise Refusal(409, "Only people with a place on the trip can say this.", "not_going")
            if eating and member.id in meal.skips:
                meal.skips.remove(member.id)
            elif not eating and member.id not in meal.skips:
                meal.skips.append(member.id)
            return {"eating": eating}

    # ----- diets ---------------------------------------------------------------------------------

    def set_diet(self, caller, body: dict) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            member.diet, member.allergies, member.notes = meal_checks.diet(body, self.settings)
            return {}

    def show_diet(self, caller) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            return {"diet": member.diet, "allergies": list(member.allergies), "notes": member.notes}

    # ----- shopping ------------------------------------------------------------------------------

    def show_shopping(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            _, trip = self._shopping_for(places, caller, trip_id)
            return shopping_view(trip, places)

    def shopping_done(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            asker, trip = self._shopping_for(places, caller, trip_id)
            self._refuse_cancelled_meals(trip)
            mark_shopped(trip, shopping_lines(self.record, self.settings, trip))
            self._log(places, asker, "marked the shopping done", trip=trip)
            return shopping_view(trip, places)

    def print_shopping(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            _, trip = self._shopping_for(places, caller, trip_id)
            lines = shopping_lines(self.record, self.settings, trip).values()
            _, text = self.post.wording.write("sheet", {
                "trip_title": trip.title,
                "going": trip.places_taken(),
                "lines": "\n".join(line_text(line) for line in lines),
            })
            return {"text": text}

    # ----- checks --------------------------------------------------------------------------------

    def _shopping_for(self, places: TripPlaces, caller, trip_id: int) -> tuple[Member, Trip]:
        asker = self._who(places, caller)
        trip = self._trip(trip_id)
        if not asker.organiser and all(meal.shopper != asker.id for meal in trip.meals):
            raise Refusal(403, "Only an organiser or the trip's shopper can see the shopping.", "not_shopper")
        return asker, trip

    def _meal(self, trip: Trip, meal_id: int) -> Meal:
        for meal in trip.meals:
            if meal.id == meal_id:
                return meal
        raise not_found("meal")

    def _refuse_cancelled_meals(self, trip: Trip) -> None:
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so its food cannot be changed.", "trip_cancelled")

    def _refuse_if_locked(self, places: TripPlaces, trip: Trip) -> None:
        if places.now >= trip.starts_at - timedelta(hours=self.settings.meal_lock_hours):
            raise Refusal(409, "It is too close to the trip to change the meals now.", "meals_locked")

    def _refuse_absent_helpers(self, trip: Trip, changes: dict) -> None:
        for role in ("cook", "shopper"):
            member_id = changes.get(role)
            if member_id is not None and not trip.is_going(member_id):
                raise Refusal(409, f"The {role} must be someone with a place on the trip.", f"{role}_not_going")

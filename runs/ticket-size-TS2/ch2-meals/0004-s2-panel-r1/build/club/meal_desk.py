"""The office's desk for food: diets, meals, who is eating, and the shopping.

These methods are part of `ClubOffice`, which supplies the lock, the records and the log.
"""

from __future__ import annotations

from . import food, meal_checks
from .meals import Diet, Meal
from .records import Member, Trip
from .refusals import Refusal, bad_request, not_found
from .views import meal_view, printable_sheet, shopping_view


class MealDesk:
    # ----- diets -------------------------------------------------------------------------------

    def show_diet(self, caller) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            diet = self.record.diets.get(member.id)
            if diet is None:
                return {"diet": food.UNKNOWN}
            return diet.to_dict() if diet.allergies else {"diet": diet.diet}

    def set_diet(self, caller, body: dict, member_id: int | None = None) -> dict:
        """A member sets their own; an organiser may set it for someone who can't."""
        with self._work() as places:
            if member_id is None:
                member = self._who(places, caller)
            else:
                organiser = self._organiser(places, caller)
                member = self.record.member(member_id)
                if member is None or not member.active:
                    raise not_found("member")
            diet, allergies = meal_checks.diet_choice(body, self.settings)
            if allergies is None:
                known = self.record.diets.get(member.id)
                allergies = known.allergies if known else []
            self.record.diets[member.id] = Diet(diet, allergies)
            if member_id is not None:
                self._log(places, organiser, "set a member's diet", member=member)
            return {}

    # ----- meals -------------------------------------------------------------------------------

    def list_meals(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            return {"meals": [meal_view(trip, meal, viewer, places) for meal in trip.meals]}

    def add_meal(self, caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._open_for_food(trip_id)
            fields = meal_checks.meal_fields(body, self.record, self.settings, trip, new=True)
            meal = Meal(id=self.record.next_meal_id(), **fields)
            trip.meals.append(meal)
            self._log(places, organiser, "added a meal", trip=trip)
            return {"id": meal.id}

    def change_meal(self, caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._open_for_food(trip_id)
            meal = self._meal(trip, meal_id)
            fields = meal_checks.meal_fields(body, self.record, self.settings, trip, new=False)
            for name, value in fields.items():
                setattr(meal, name, value)
            self._log(places, organiser, "changed a meal", trip=trip)
            return {}

    def remove_meal(self, caller, trip_id: int, meal_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            trip.meals.remove(self._meal(trip, meal_id))
            self._log(places, organiser, "removed a meal", trip=trip)
            return {}

    def set_attendance(self, caller, trip_id: int, meal_id: int, body: dict) -> dict:
        """Skip a meal or rejoin it. An organiser may do it for a member who phones."""
        with self._work() as places:
            asker = self._who(places, caller)
            if not asker.organiser and body.get("member_id") not in (None, asker.id):
                raise Refusal(403, "You can only skip or rejoin meals for yourself.", "not_your_booking")
            member, for_someone_else = self._member_acted_for(asker, body)
            trip = self._open_for_food(trip_id)
            meal = self._meal(trip, meal_id)
            if not food.has_place(self.record, trip, member.id):
                raise Refusal(409, "Only someone with a place on the trip can skip or rejoin its meals.",
                              "not_going")
            eating = body.get("eating")
            if not isinstance(eating, bool):
                raise bad_request("Please say whether you are eating: true or false.", "eating_bad")
            if eating and member.id in meal.out:
                meal.out.remove(member.id)
            elif not eating and member.id not in meal.out:
                meal.out.append(member.id)
            if for_someone_else:
                self._log(places, asker, "changed who is eating a meal", member=member, trip=trip)
            return {"eating": eating}

    # ----- shopping ----------------------------------------------------------------------------

    def shopping(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            _, trip = self._buyer(places, caller, trip_id)
            return shopping_view(trip, places)

    def shopping_sheet(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            _, trip = self._buyer(places, caller, trip_id)
            return printable_sheet(trip, places)

    def mark_shopping_done(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            member, trip = self._buyer(places, caller, trip_id)
            self._open_for_food(trip_id)
            food.mark_bought(self.record, self.settings, trip)
            if member.organiser:
                self._log(places, member, "marked the shopping done", trip=trip)
            return shopping_view(trip, places)

    def undo_shopping_done(self, caller, trip_id: int) -> dict:
        """For shopping marked done by mistake."""
        with self._work() as places:
            member, trip = self._buyer(places, caller, trip_id)
            food.undo_bought(trip)
            if member.organiser:
                self._log(places, member, "undid the shopping done mark", trip=trip)
            return shopping_view(trip, places)

    # ----- shared --------------------------------------------------------------------------------

    def _buyer(self, places, caller, trip_id: int) -> tuple[Member, Trip]:
        """Shopping is for organisers and for anyone shopping for a meal on this trip."""
        member = self._who(places, caller)
        trip = self._trip(trip_id)
        if not member.organiser and not food.is_shopper(trip, member.id):
            raise Refusal(403, "Only an organiser or a shopper for this trip can use its shopping list.",
                          "not_shopper")
        return member, trip

    def _open_for_food(self, trip_id: int) -> Trip:
        trip = self._trip(trip_id)
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so its food can no longer be changed.",
                          "trip_cancelled")
        return trip

    def _meal(self, trip: Trip, meal_id: int) -> Meal:
        meal = trip.meal(meal_id)
        if meal is None:
            raise not_found("meal")
        return meal

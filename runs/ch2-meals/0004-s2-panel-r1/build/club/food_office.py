"""The food side of the club office: what each food request may do and who may ask.

Mixed into `ClubOffice`, so it shares its one lock, clock, saving and post.
"""

from __future__ import annotations

from . import food_views
from .food_records import FoodNeeds
from .kitchen import WHO_SEES, Kitchen
from .refusals import Refusal


class FoodOffice:
    # ----- diets ---------------------------------------------------------------------------------

    def set_diet(self, caller, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            old = self.record.food_needs.get(member.id)
            needs = Kitchen(places).read_needs(body, old, keep_notes=not for_someone_else)
            self.record.food_needs[member.id] = needs
            if for_someone_else:
                self._log(places, asker, "recorded a member's diet", member=member)
            return {}

    def show_diet(self, caller) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            needs = self.record.food_needs.get(member.id)
            return {**(needs or FoodNeeds()).to_dict(), "recorded": needs is not None, "who_sees": WHO_SEES}

    def set_guest_diet(self, caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            trip = self._trip(trip_id)
            Kitchen(places).set_guest_needs(trip, member, body)
            if for_someone_else:
                self._log(places, asker, "recorded a guest's diet", member=member, trip=trip)
            return {}

    # ----- meals ---------------------------------------------------------------------------------

    def add_meal(self, caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            meal = Kitchen(places).add_meal(trip, body)
            self._log(places, organiser, "added a meal", trip=trip)
            return {"id": meal.id}

    def list_meals(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            return food_views.menu(self._trip(trip_id), viewer, places)

    def change_meal(self, caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            Kitchen(places).change_meal(trip, meal_id, body)
            self._log(places, organiser, "changed a meal", trip=trip)
            return {}

    def delete_meal(self, caller, trip_id: int, meal_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            Kitchen(places).delete_meal(trip, meal_id)
            self._log(places, organiser, "removed a meal", trip=trip)
            return {}

    def set_attendance(self, caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            trip = self._trip(trip_id)
            Kitchen(places).set_attendance(trip, meal_id, member, body)
            if for_someone_else:
                self._log(places, asker, "changed who is eating", member=member, trip=trip)
            return {}

    # ----- shopping --------------------------------------------------------------------------------

    def show_shopping(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            trip = self._shoppers_trip(places, caller, trip_id)
            return Kitchen(places).shopping(trip)

    def shopping_done(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            trip = self._shoppers_trip(places, caller, trip_id)
            Kitchen(places).shopping_done(trip)
            return Kitchen(places).shopping(trip)

    def undo_shopping_done(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            trip = self._shoppers_trip(places, caller, trip_id)
            Kitchen(places).undo_shopping_done(trip)
            return Kitchen(places).shopping(trip)

    def _shoppers_trip(self, places, caller, trip_id: int):
        """The shopping is for organisers and for the shopper of a meal on the trip."""
        member = self._who(places, caller)
        trip = self._trip(trip_id)
        shops = not trip.cancelled and any(meal.shopper == member.id for meal in trip.meals)
        if not (member.organiser or shops):
            raise Refusal(403, "Only an organiser or this trip's shopper can see the shopping.", "not_shopper")
        return trip

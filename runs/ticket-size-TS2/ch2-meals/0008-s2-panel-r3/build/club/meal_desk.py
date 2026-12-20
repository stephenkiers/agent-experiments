"""The club office's food desk: meals, diets, skipping a meal and the shopping.

Who may do what:

- organisers add, change and remove meals, until the plan locks; after that they may only name the
  cook and shopper;
- anyone logged in reads the meal plan; diet and allergy counts are for organisers and that meal's
  cook; only organisers see who has what; nobody but the writer ever sees their notes;
- the shopping list is for organisers and the shoppers of the trip's meals.
"""

from __future__ import annotations

from datetime import timedelta

from . import checks, food, meal_checks
from .records import Diet, Meal, Member, Trip
from .refusals import Refusal, bad_request, not_found


class MealDesk:
    """Mixed into `ClubOffice`, whose lock, records and checks of who is asking it uses."""

    # ----- meals ---------------------------------------------------------------------------------

    def add_meal(self, caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            self._refuse_if_plan_locked(places, trip)
            changes = meal_checks.meal_changes(body, self.settings, new=True)
            self._check_roles(trip, changes)
            self.record.last_meal_id += 1
            meal = Meal(id=self.record.last_meal_id, **changes)
            trip.meals.append(meal)
            self._log(places, organiser, "added a meal", trip=trip)
            return {"id": meal.id}

    def change_meal(self, caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            meal = self._meal(trip, meal_id)
            if any(key in body for key in meal_checks.PLAN_FIELDS):
                self._refuse_if_plan_locked(places, trip)
            else:
                self._refuse_if_food_is_off(trip)
            changes = meal_checks.meal_changes(body, self.settings, new=False)
            self._check_roles(trip, changes)
            for key, value in changes.items():
                setattr(meal, key, value)
            self._log(places, organiser, "changed a meal", trip=trip)
            return {}

    def remove_meal(self, caller, trip_id: int, meal_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            meal = self._meal(trip, meal_id)
            self._refuse_if_plan_locked(places, trip)
            trip.meals.remove(meal)
            self._log(places, organiser, "removed a meal", trip=trip)
            return {}

    def list_meals(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            reply = {"meals": [self._meal_view(trip, meal, viewer) for meal in trip.meals]}
            if viewer.organiser:
                reply["people"] = [self._person(booking) for booking in trip.going]
            return reply

    def _meal_view(self, trip: Trip, meal: Meal, viewer: Member) -> dict:
        eating = food.eaters(self.record, trip, meal, self.settings)
        view = {"id": meal.id, "name": meal.name, "kind": meal.kind, "ingredients": meal.ingredients,
                "variants": meal.variants, "headcount": len(eating), "cook": meal.cook, "shopper": meal.shopper}
        if trip.is_going(viewer.id):
            view["eating"] = viewer.id not in meal.skipping
        if viewer.organiser or viewer.id == meal.cook:
            view["diet_counts"] = food.diet_counts(eating)
            view["allergy_flags"] = [
                {"allergen": allergen, "count": count}
                for allergen, count in food.allergy_counts(meal, eating, self.settings).items()]
        return view

    def _person(self, booking) -> dict:
        """A line of the organisers' list. Notes are never part of it."""
        member = self.record.member(booking.member_id)
        diet = self.record.diets.get(booking.member_id)
        return {"member_id": booking.member_id,
                "name": member.name if member else "Former member",
                "diet": diet.diet if diet else food.NO_DIET,
                "allergies": list(diet.allergies) if diet else [],
                "recorded": diet is not None,
                "guest_name": booking.guest_name}   # nothing is recorded about guests

    def _meal(self, trip: Trip, meal_id: int) -> Meal:
        meal = trip.meal(meal_id)
        if meal is None:
            raise not_found("meal")
        return meal

    def _check_roles(self, trip: Trip, changes: dict) -> None:
        for key in ("cook", "shopper"):
            member_id = changes.get(key)
            if member_id is None:
                continue
            member = self.record.member(member_id)
            if member is None or not member.active or not trip.is_going(member_id):
                raise Refusal(409, f"The {key} must be someone who has a place on this trip.", f"{key}_not_going")

    def _refuse_if_food_is_off(self, trip: Trip) -> None:
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so its food can no longer be changed.",
                          "trip_cancelled")

    def _refuse_if_plan_locked(self, places, trip: Trip) -> None:
        self._refuse_if_food_is_off(trip)
        if places.now >= trip.starts_at - timedelta(hours=self.settings.meal_lock_hours):
            raise Refusal(409, "The meal plan for this trip is now locked, because the shopping is being done.",
                          "meals_locked")

    # ----- skipping a meal -----------------------------------------------------------------------

    def set_attendance(self, caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            trip = self._trip(trip_id)
            meal = self._meal(trip, meal_id)
            if "eating" not in body:
                raise bad_request("Please say whether you are eating.", "eating_required")
            eating = checks.yes_or_no(body, "eating", "eating choice")
            self._refuse_if_food_is_off(trip)
            if not trip.is_going(member.id):
                raise Refusal(409, "Only someone with a place on this trip can say whether they are eating.",
                              "not_going")
            if eating and member.id in meal.skipping:
                meal.skipping.remove(member.id)
            elif not eating and member.id not in meal.skipping:
                meal.skipping.append(member.id)
            if for_someone_else:
                self._log(places, asker, "changed who is eating a meal", member=member, trip=trip)
            return {"eating": eating}

    # ----- shopping ------------------------------------------------------------------------------

    def shopping_list(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            trip = self._shopping_trip(places, caller, trip_id)[1]
            needed = food.amounts_needed(self.record, trip, self.settings)
            if trip.bought is None:
                return {"items": [_item(line) for line in needed.values()], "done": False}
            short = food.top_ups(needed, trip.bought, self.settings)
            items = []
            for key in {**trip.bought, **needed}:
                line = trip.bought.get(key)
                entry = _item(line or needed[key])
                if line is None:
                    entry["quantity"] = 0       # new since the shopping: all of it is top-up
                entry["top_up"] = food.plain_number(short[key].quantity) if key in short else 0
                items.append(entry)
            return {"items": items, "done": True}

    def shopping_done(self, caller, trip_id: int) -> dict:
        """Record what has been bought. Saying it again adds any top-up; it never shrinks."""
        with self._work() as places:
            member, trip = self._shopping_trip(places, caller, trip_id)
            self._refuse_if_food_is_off(trip)
            if not trip.meals:
                raise Refusal(409, "There are no meals on this trip, so there is nothing to shop for.", "no_meals")
            bought = dict(trip.bought or {})
            for key, line in food.amounts_needed(self.record, trip, self.settings).items():
                if key not in bought or line.quantity > bought[key].quantity:
                    bought[key] = line
            trip.bought = bought
            trip.top_up_told = {}
            self._log(places, member, "marked the shopping done", trip=trip)
            return {}

    def undo_shopping_done(self, caller, trip_id: int) -> dict:
        """For a tick made by mistake: forget what was recorded as bought."""
        with self._work() as places:
            member, trip = self._shopping_trip(places, caller, trip_id)
            self._refuse_if_food_is_off(trip)
            if trip.bought is not None:
                trip.bought = None
                trip.top_up_told = {}
                self._log(places, member, "undid the shopping done", trip=trip)
            return {}

    def _shopping_trip(self, places, caller, trip_id: int) -> tuple[Member, Trip]:
        member = self._who(places, caller)
        trip = self._trip(trip_id)
        if not member.organiser and not any(meal.shopper == member.id for meal in trip.meals):
            raise Refusal(403, "The shopping list is for organisers and the trip's shoppers.", "shoppers_only")
        return member, trip

    # ----- diets ---------------------------------------------------------------------------------

    def show_diet(self, caller) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            diet = self.record.diets.get(member.id)
            return {**(diet or Diet()).to_dict(), "recorded": diet is not None}

    def set_diet(self, caller, body: dict) -> dict:
        """What the body leaves out is kept, so changing diet never wipes an allergy by accident.

        An organiser may record it for a member (`member_id`), but not that member's notes.
        """
        with self._work() as places:
            asker = self._who(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            old = self.record.diets.get(member.id) or Diet()
            diet = Diet(meal_checks.diet_name(body.get("diet"), self.settings), old.allergies, old.notes)
            if "allergies" in body:
                diet.allergies = meal_checks.words(body["allergies"], "allergies")
            if "notes" in body and not for_someone_else:
                diet.notes = meal_checks.notes(body["notes"])
            self.record.diets[member.id] = diet
            if for_someone_else:
                self._log(places, asker, "recorded a member's diet", member=member)
            return {}


def _item(line: food.Line) -> dict:
    return {"item": line.item, "quantity": food.plain_number(line.quantity), "unit": line.unit}

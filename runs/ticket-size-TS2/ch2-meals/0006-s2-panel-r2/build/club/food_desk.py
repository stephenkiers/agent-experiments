"""The food side of the club office: meals, diets and shopping. Mixed into `ClubOffice`."""

from __future__ import annotations

from . import checks, food_checks
from .food_views import allergy_flags, meal_view, people
from .kitchen import mark_bought, meals_of, plan_is_locked, shopping_needed, top_up
from .larder import Diet, Meal
from .places import TripPlaces
from .records import Member, Trip
from .refusals import Refusal, bad_request, not_found

WHO_SEES = ("Organisers can see your diet and allergies. Cooks see only totals. "
            "Your notes are shown to nobody but you.")
ROLES = (("cook", "cook"), ("shopper", "shopper"))


class FoodDesk:
    # ----- meals -----------------------------------------------------------------------------------

    def create_meal(self, caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            self._refuse_if_plan_closed(trip, places)
            meal = Meal(
                id=self.record.last_meal_id + 1,
                trip_id=trip.id,
                name=food_checks.name(body, "name", "name of the meal", required=True),
                kind=food_checks.meal_kind(body, self.settings, required=True),
                ingredients=food_checks.ingredients(body.get("ingredients")),
                variants=food_checks.variants(body.get("variants"), self.settings),
                **self._roles(trip, body),
            )
            self.record.last_meal_id = meal.id
            self.record.meals[meal.id] = meal
            self._log(places, organiser, "added a meal", trip=trip)
            return {"id": meal.id, "allergy_flags": allergy_flags(trip, meal, places)}

    def change_meal(self, caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            meal = self._meal(trip, meal_id)
            changes = {}
            if any(key in body for key in ("name", "kind", "ingredients", "variants")):
                self._refuse_if_plan_closed(trip, places)
            if "name" in body:
                changes["name"] = food_checks.name(body, "name", "name of the meal", required=True)
            if "kind" in body:
                changes["kind"] = food_checks.meal_kind(body, self.settings, required=True)
            if "ingredients" in body:
                changes["ingredients"] = food_checks.ingredients(body["ingredients"])
            if "variants" in body:
                changes["variants"] = food_checks.variants(body["variants"], self.settings)
            changes.update(self._roles(trip, body))
            for key, value in changes.items():
                setattr(meal, key, value)
            self._log(places, organiser, "changed a meal", trip=trip)
            return {"allergy_flags": allergy_flags(trip, meal, places)}

    def delete_meal(self, caller, trip_id: int, meal_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            meal = self._meal(trip, meal_id)
            self._refuse_if_plan_closed(trip, places)
            del self.record.meals[meal.id]
            self._log(places, organiser, "removed a meal", trip=trip)
            return {}

    def list_meals(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            reply = {"meals": [meal_view(trip, meal, viewer, places) for meal in meals_of(trip, places)]}
            if viewer.organiser:
                reply["people"] = people(trip, places)
            return reply

    def attend(self, caller, trip_id: int, meal_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            trip = self._trip(trip_id)
            meal = self._meal(trip, meal_id)
            eating = body.get("eating")
            if not isinstance(eating, bool):
                raise bad_request("Please say whether you are eating: true or false.", "eating_bad")
            if trip.cancelled:
                raise Refusal(409, "This trip has been cancelled.", "trip_cancelled")
            if not trip.is_going(member.id):
                raise Refusal(409, "Only someone with a place on this trip can say this.", "not_going")
            if eating and member.id in meal.skipping:
                meal.skipping.remove(member.id)
            elif not eating and member.id not in meal.skipping:
                meal.skipping.append(member.id)
            if for_someone_else:
                self._log(places, asker, "changed who eats a meal", member=member, trip=trip)
            return {"eating": eating}

    def _meal(self, trip: Trip, meal_id: int) -> Meal:
        meal = self.record.meals.get(meal_id)
        if meal is None or meal.trip_id != trip.id:
            raise not_found("meal")
        return meal

    def _roles(self, trip: Trip, body: dict) -> dict:
        """The cook and shopper named in a body; each must have a place on the trip, or be null."""
        roles = {}
        for key, label in ROLES:
            if key not in body:
                continue
            member_id = body[key]
            if member_id is not None and (not isinstance(member_id, int) or isinstance(member_id, bool)
                                          or not trip.is_going(member_id)
                                          or not getattr(self.record.member(member_id), "active", False)):
                raise bad_request(f"The {label} must be a member with a place on this trip.", f"{key}_bad")
            roles[key] = member_id
        return roles

    def _refuse_if_plan_closed(self, trip: Trip, places: TripPlaces) -> None:
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled.", "trip_cancelled")
        if plan_is_locked(trip, places):
            raise Refusal(409, "The meal plan for this trip is now locked, so meals cannot be changed.",
                          "meals_locked")

    # ----- diets -----------------------------------------------------------------------------------

    def set_diet(self, caller, body: dict) -> dict:
        """Anything left out of the body is kept, so an allergy is never dropped by accident."""
        with self._work() as places:
            member = self._who(places, caller)
            old = self.record.diets.get(member.id)
            diet = checks.text(body, "diet", "diet") or ""
            if diet not in self.settings.diets:
                raise bad_request(f"The diet must be one of: {', '.join(self.settings.diets)}.", "diet_bad")
            allergies = old.allergies if old else []
            if body.get("allergies") is not None:
                allergies = food_checks.words(body["allergies"], "allergies")
            notes = checks.text(body, "notes", "notes", required=False)
            if notes is None:
                notes = old.notes if old else ""
            self.record.diets[member.id] = Diet(diet, allergies, notes)
            return {"diet": diet}

    def show_diet(self, caller) -> dict:
        with self._work() as places:
            member = self._who(places, caller)
            told = self.record.diets.get(member.id)
            mine = (told or Diet("none")).to_dict(include_private=True)
            return {**mine, "recorded": told is not None, "who_sees_this": WHO_SEES}

    # ----- shopping --------------------------------------------------------------------------------

    def shopping_list(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            trip = self._trip(trip_id)
            self._refuse_unless_shopping_for(viewer, trip, places)
            return self._shopping_view(trip, places)

    def shopping_done(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            trip = self._trip(trip_id)
            self._refuse_unless_shopping_for(asker, trip, places)
            if not shopping_needed(trip, places):
                raise Refusal(409, "There is nothing to buy for this trip.", "nothing_to_buy")
            mark_bought(trip, places)
            if asker.organiser:
                self._log(places, asker, "marked shopping done", trip=trip)
            return self._shopping_view(trip, places)

    def _refuse_unless_shopping_for(self, member: Member, trip: Trip, places: TripPlaces) -> None:
        if member.organiser or any(meal.shopper == member.id for meal in meals_of(trip, places)):
            return
        raise Refusal(403, "Only an organiser or a shopper for this trip can do that.", "not_shopper")

    def _shopping_view(self, trip: Trip, places: TripPlaces) -> dict:
        """Before shopping: what to buy. After: what was bought, and any top-up still needed."""
        needed = shopping_needed(trip, places)
        shopping = self.record.shopping.get(trip.id)
        if shopping is None:
            return {"items": needed, "done": False, "top_up": []}
        return {"items": [dict(line) for line in shopping.bought], "done": True,
                "top_up": top_up(needed, shopping)}

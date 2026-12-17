"""The club's rules for food: diets, the meal plan, who is eating and the shopping.

Who may ask is checked by the office; what may be done, and when, is checked here.
"""

from __future__ import annotations

from datetime import timedelta

from . import catering, checks
from .checks import MISSING
from .food_records import NO_DIET, UNITS, FoodNeeds, Meal
from .places import TripPlaces
from .records import Member, Trip
from .refusals import Refusal, bad_request, not_found

PLAN_FIELDS = ("name", "kind", "ingredients", "variants")
WHO_SEES = ("Organisers can see your diet and allergies by name. A meal's cook sees only how many "
            "people need what, never names. Your notes are seen by you alone.")
MOST_PER_PERSON = 1_000_000


class Kitchen:
    def __init__(self, places: TripPlaces):
        self.places = places
        self.record = places.record
        self.settings = places.settings

    # ----- diets ---------------------------------------------------------------------------------

    def read_needs(self, body: dict, old: FoodNeeds | None, keep_notes: bool = True) -> FoodNeeds:
        """Allergies or notes left out stay as they were, so nobody loses an allergy by accident."""
        old = old or FoodNeeds()
        diet = checks.text(body, "diet", "diet") or ""
        diets = [NO_DIET, *self.settings.diet_fallbacks]
        if diet not in diets:
            raise bad_request(f"Please choose one of these diets: {', '.join(diets)}.", "diet_bad")
        allergies = old.allergies
        if "allergies" in body:
            allergies = _words(body["allergies"], "allergies")
        notes = old.notes
        if "notes" in body and keep_notes:
            notes = checks.text(body, "notes", "notes", required=False) or ""
        return FoodNeeds(diet, allergies, notes)

    def set_guest_needs(self, trip: Trip, member: Member, body: dict) -> None:
        self._refuse_if_closed(trip)
        booking = trip.booking_of(member.id)
        if not booking or not booking.guest_name:
            raise Refusal(409, "There is no guest on that booking.", "no_guest")
        old = FoodNeeds.from_dict(booking.guest_needs) if booking.guest_needs else None
        booking.guest_needs = self.read_needs(body, old, keep_notes=False).to_dict(keep_notes=False)

    # ----- the meal plan -------------------------------------------------------------------------

    def add_meal(self, trip: Trip, body: dict) -> Meal:
        self._refuse_if_locked(trip)
        for key, label in (("name", "meal's name"), ("kind", "kind of meal"), ("ingredients", "ingredients")):
            if body.get(key) is None:
                raise bad_request(f"Please give the {label}.", f"{key}_required")
        changes = self._read_meal(trip, body)
        self.record.last_meal_id += 1
        meal = Meal(id=self.record.last_meal_id, **changes)
        trip.meals.append(meal)
        return meal

    def change_meal(self, trip: Trip, meal_id: int, body: dict) -> None:
        meal = self.meal(trip, meal_id)
        self._refuse_if_closed(trip)
        if any(key in body for key in PLAN_FIELDS):
            self._refuse_if_locked(trip)  # cook and shopper may still be changed up to the start
        for key, value in self._read_meal(trip, body).items():
            setattr(meal, key, value)

    def delete_meal(self, trip: Trip, meal_id: int) -> None:
        meal = self.meal(trip, meal_id)
        self._refuse_if_locked(trip)
        trip.meals.remove(meal)

    def meal(self, trip: Trip, meal_id: int) -> Meal:
        for meal in trip.meals:
            if meal.id == meal_id:
                return meal
        raise not_found("meal")

    def set_attendance(self, trip: Trip, meal_id: int, member: Member, body: dict) -> None:
        meal = self.meal(trip, meal_id)
        self._refuse_if_closed(trip)
        eating = body.get("eating")
        if not isinstance(eating, bool):
            raise bad_request("Please say whether you are eating: true or false.", "eating_bad")
        if not trip.is_going(member.id):
            raise Refusal(409, "Only someone with a place on the trip can do that.", "not_going")
        meal.skipping = [member_id for member_id in meal.skipping if member_id != member.id]
        if not eating:
            meal.skipping.append(member.id)

    # ----- shopping --------------------------------------------------------------------------------

    def shopping(self, trip: Trip) -> dict:
        need = catering.shopping_need(self.record, trip, self.settings)
        done = trip.bought is not None
        return {"items": list(need.values()), "done": done,
                "bought": list(trip.bought.values()) if done else [],
                "top_up": catering.top_up(need, trip.bought) if done else []}

    def shopping_done(self, trip: Trip) -> None:
        """Record what has been bought. Pressing again after a top-up adds it; nothing shrinks."""
        self._refuse_if_closed(trip)
        need = catering.shopping_need(self.record, trip, self.settings)
        bought = dict(trip.bought or {})
        for key, line in need.items():
            if line["quantity"] > bought.get(key, {}).get("quantity", 0):
                bought[key] = line
        trip.bought = bought
        trip.last_need = {key: line["quantity"] for key, line in need.items()}

    def undo_shopping_done(self, trip: Trip) -> None:
        """For a button pressed by mistake."""
        self._refuse_if_closed(trip)
        trip.bought = None
        trip.last_need = {}

    # ----- when changes are allowed ----------------------------------------------------------------

    def _refuse_if_closed(self, trip: Trip) -> None:
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so its food cannot be changed.", "trip_cancelled")
        if trip.has_started(self.places.now):
            raise Refusal(409, "This trip has already started, so its food cannot be changed.", "trip_started")

    def _refuse_if_locked(self, trip: Trip) -> None:
        self._refuse_if_closed(trip)
        if self.places.now >= trip.starts_at - timedelta(hours=self.settings.meal_lock_hours):
            raise Refusal(409, "The meal plan is now fixed because the trip is so close.", "meals_locked")

    # ----- reading a meal from a request -------------------------------------------------------------

    def _read_meal(self, trip: Trip, body: dict) -> dict:
        """The fields given in the body, checked. Nothing is changed unless all of them are right."""
        found: dict = {}
        if "name" in body:
            found["name"] = checks.text(body, "name", "meal's name")
            if not found["name"]:
                raise bad_request("Please give the meal a name.", "name_required")
        if "kind" in body:
            found["kind"] = checks.text(body, "kind", "kind of meal")
            if found["kind"] not in self.settings.meal_kinds:
                kinds = ", ".join(self.settings.meal_kinds)
                raise bad_request(f"The kind of meal must be one of: {kinds}.", "kind_bad")
        if "ingredients" in body:
            found["ingredients"] = _ingredients(body["ingredients"])
        if "variants" in body:
            variants = body["variants"]
            if not isinstance(variants, dict) or any(diet not in self.settings.diet_fallbacks for diet in variants):
                diets = ", ".join(self.settings.diet_fallbacks)
                raise bad_request(f"Variants must list ingredients under these diets: {diets}.", "variants_bad")
            found["variants"] = {diet: _ingredients(items) for diet, items in variants.items()}
        for job in ("cook", "shopper"):
            if body.get(job, MISSING) is not MISSING:
                found[job] = self._job_holder(trip, body[job], job)
        return found

    def _job_holder(self, trip: Trip, member_id: object, job: str) -> int | None:
        if member_id is None:
            return None
        member = None
        if isinstance(member_id, int) and not isinstance(member_id, bool):
            member = self.record.member(member_id)
        if member is None or not member.active or not trip.is_going(member.id):
            raise bad_request(f"The {job} must be someone with a place on this trip.", f"{job}_not_going")
        return member.id


def _words(value: object, label: str) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(word, str) for word in value):
        raise bad_request(f"The {label} must be a list of words.", f"{label}_bad")
    return list(dict.fromkeys(word.strip() for word in value if word.strip()))


def _ingredients(value: object) -> list[dict]:
    if not isinstance(value, list) or any(not isinstance(entry, dict) for entry in value):
        raise bad_request("The ingredients must be a list.", "ingredients_bad")
    return [_ingredient(entry) for entry in value]


def _ingredient(entry: dict) -> dict:
    item = checks.text(entry, "item", "ingredient's name")
    if not item:
        raise bad_request("Please give each ingredient a name.", "item_required")
    amount = entry.get("per_person")
    if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not 0 <= amount <= MOST_PER_PERSON:
        raise bad_request(f"Please say how much {item} each person needs, as a number.", "per_person_bad")
    unit = entry.get("unit")
    if unit not in UNITS:
        raise bad_request(f"The unit for {item} must be g, ml or each.", "unit_bad")
    return {"item": item, "per_person": amount, "unit": unit,
            "allergens": _words(entry.get("allergens") or [], "allergens")}

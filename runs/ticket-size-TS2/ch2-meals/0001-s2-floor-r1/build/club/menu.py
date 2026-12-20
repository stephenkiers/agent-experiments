"""Organisers' changes to a trip's meals, and members' changes to their own diet."""

from __future__ import annotations

from . import checks
from .food import DIETS, UNITS
from .records import ClubRecord, Ingredient, Meal, Member, Trip
from .refusals import Refusal, bad_request, not_found


def add_meal(record: ClubRecord, trip: Trip, body: dict) -> Meal:
    _refuse_if_cancelled(trip)
    values = _meal_values(body, new=True)
    _check_alternative(trip, None, values.get("instead_of"))
    meal = Meal(record.next_meal_id(), **{"ingredients": [], **values})
    trip.meals.append(meal)
    return meal


def change_meal(trip: Trip, meal_id: int, body: dict) -> None:
    meal = find_meal(trip, meal_id)
    _refuse_if_cancelled(trip)
    values = _meal_values(body, new=False)  # all checked before anything changes
    if "instead_of" in values:
        _check_alternative(trip, meal, values["instead_of"])
    for name, value in values.items():
        setattr(meal, name, value)


def remove_meal(trip: Trip, meal_id: int) -> None:
    meal = find_meal(trip, meal_id)
    if any(other.instead_of == meal.id for other in trip.meals):
        raise Refusal(409, "This meal has an alternative dish, so please remove that one first.",
                      "meal_has_alternative")
    trip.meals.remove(meal)


def find_meal(trip: Trip, meal_id: int) -> Meal:
    meal = trip.meal(meal_id)
    if meal is None:
        raise not_found("meal")
    return meal


def set_diet(member: Member, body: dict) -> None:
    """What is left out stays as it was, so a change of diet never loses an allergy by accident.
    An empty list or empty text clears it."""
    diet = checks.one_of(body, "diet", "diet", DIETS)
    allergies = checks.words(body, "allergies", "allergies")
    notes = checks.text(body, "notes", "notes", required=False)
    member.diet = diet
    if allergies is not None:
        member.allergies = allergies
    if notes is not None:
        member.diet_notes = notes


def _refuse_if_cancelled(trip: Trip) -> None:
    if trip.cancelled:
        raise Refusal(409, "This trip has been cancelled, so its meals cannot be planned.", "trip_cancelled")


def _meal_values(body: dict, new: bool) -> dict:
    """The fields of a meal that were given, checked. A new meal must have a name and a kind."""
    values: dict = {}
    for key, label in (("name", "meal's name"), ("kind", "kind of meal")):
        if new or key in body:
            values[key] = checks.text(body, key, label)
            if not values[key]:
                raise bad_request(f"Please give the {label}.", f"{key}_required")
    if "ingredients" in body:
        values["ingredients"] = _ingredients(body["ingredients"])
    if "suits" in body:
        values["suits"] = checks.one_of(body, "suits", "diet the meal suits", DIETS)
    if "instead_of" in body:
        values["instead_of"] = checks.whole_number(body, "instead_of", "meal it replaces", required=False)
    return values


def _ingredients(value: object) -> list[Ingredient]:
    if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
        raise bad_request("The ingredients must be a list, one entry for each item.", "ingredients_bad")
    ingredients = []
    for entry in value:
        item = checks.text(entry, "item", "ingredient's name")
        if not item:
            raise bad_request("Please give each ingredient a name.", "item_required")
        ingredients.append(Ingredient(
            item,
            checks.amount(entry, "per_person", "amount per person"),
            checks.one_of(entry, "unit", "unit", UNITS),
            checks.words(entry, "allergens", "allergens") or [],
        ))
    return ingredients


def _check_alternative(trip: Trip, meal: Meal | None, instead_of: int | None) -> None:
    """An alternative stands in for a main dish of the same trip, never for another alternative."""
    if instead_of is None:
        return
    main = find_meal(trip, instead_of)
    has_alternatives = meal is not None and any(other.instead_of == meal.id for other in trip.meals)
    if main is meal or main.instead_of is not None or has_alternatives:
        raise bad_request("An alternative dish can only stand in for a main dish.", "instead_of_bad")

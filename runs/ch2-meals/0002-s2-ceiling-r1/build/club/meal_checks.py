"""Reading meals and diets from a request body, refusing in plain words when one is wrong."""

from __future__ import annotations

import math

from . import checks
from .records import Diet, Ingredient
from .refusals import bad_request
from .settings import ClubSettings

UNITS = ("g", "ml", "each")
MOST_PER_PERSON = 1_000_000


def name(body: dict, key: str, label: str) -> str:
    """A short piece of text that must not be empty; runs of spaces become one."""
    value = " ".join(checks.text(body, key, label).split())
    if not value:
        raise bad_request(f"Please give the {label}.", f"{key}_required")
    return value


def words(value: object, label: str) -> list[str]:
    """A list of words such as allergens, compared in lower case."""
    if not isinstance(value, list) or not all(isinstance(word, str) and word.strip() for word in value):
        raise bad_request(f"The {label} must be a list of words.", "words_bad")
    return list(dict.fromkeys(" ".join(word.split()).casefold() for word in value))


def kind(body: dict, settings: ClubSettings) -> str:
    value = name(body, "kind", "kind of meal").lower()
    if value not in settings.meal_kinds:
        raise bad_request(f"The kind of meal must be one of: {', '.join(settings.meal_kinds)}.", "kind_bad")
    return value


def ingredients(value: object) -> list[Ingredient]:
    if not isinstance(value, list) or not all(isinstance(each, dict) for each in value):
        raise bad_request("The ingredients must be a list.", "ingredients_bad")
    return [_ingredient(each) for each in value]


def _ingredient(given: dict) -> Ingredient:
    item = name(given, "item", "name of each ingredient")
    amount = given.get("per_person")
    if (isinstance(amount, bool) or not isinstance(amount, (int, float))
            or not 0 <= amount <= MOST_PER_PERSON or not math.isfinite(amount)):
        raise bad_request("The amount per person must be a number of zero or more.", "per_person_bad")
    unit = given.get("unit")
    if unit not in UNITS:
        raise bad_request("The unit must be g, ml or each.", "unit_bad")
    allergens = given.get("allergens")
    return Ingredient(item, amount, unit, [] if allergens is None else words(allergens, "allergens"))


def variants(value: object, settings: ClubSettings) -> dict[str, list[Ingredient]]:
    if not isinstance(value, dict):
        raise bad_request("The variants must list ingredients for each diet.", "variants_bad")
    found = {}
    for diet, dish in value.items():
        if diet.strip().lower() not in settings.diet_fallbacks:
            raise bad_request(f"The club does not have a diet called {diet}.", "diet_unknown")
        found[diet.strip().lower()] = ingredients(dish)
    return found


def diet(body: dict, settings: ClubSettings) -> Diet:
    chosen = name(body, "diet", "diet").lower()
    if chosen != "none" and chosen not in settings.diet_fallbacks:
        known = ", ".join(["none", *settings.diet_fallbacks])
        raise bad_request(f"The diet must be one of: {known}.", "diet_unknown")
    allergies = body.get("allergies")
    notes = checks.text(body, "notes", "notes", required=False) or ""
    return Diet(chosen, [] if allergies is None else words(allergies, "allergies"), notes)

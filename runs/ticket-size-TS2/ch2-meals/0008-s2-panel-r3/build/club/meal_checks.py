"""Reading meals and diets from a request body, refusing in plain words when something is wrong."""

from __future__ import annotations

import math

from . import checks
from .food import NO_DIET, UNITS
from .refusals import bad_request
from .settings import ClubSettings

# The parts of a meal that are the plan itself, and so are fixed once the plan locks.
PLAN_FIELDS = ("name", "kind", "ingredients", "variants")

MOST_LINES = 100
MOST_PER_PERSON = 100_000
LONGEST_WORD = 40
LONGEST_NAME = 100
LONGEST_NOTES = 2000


def meal_changes(body: dict, settings: ClubSettings, new: bool) -> dict:
    """The meal's fields that the body gives, checked. A new meal must have the first three."""
    changes = {}
    for key, label in (("name", "meal's name"), ("kind", "kind of meal")):
        if new or key in body:
            changes[key] = _short_text(checks.text(body, key, label), key, label, LONGEST_NAME)
    if new or "ingredients" in body:
        changes["ingredients"] = _ingredients(body.get("ingredients"))
    if "variants" in body:
        changes["variants"] = _variants(body["variants"], settings)
    for key in ("cook", "shopper"):
        if key in body:
            value = body[key]
            if value is not None and (isinstance(value, bool) or not isinstance(value, int)):
                raise bad_request(f"The {key} must be given by their member number.", f"{key}_bad")
            changes[key] = value
    return changes


def _short_text(value: str, key: str, label: str, longest: int) -> str:
    value = " ".join(value.split())     # no line breaks: these go into mail subjects
    if not value:
        raise bad_request(f"Please give the {label}.", f"{key}_required")
    if len(value) > longest:
        raise bad_request(f"The {label} is too long.", f"{key}_too_long")
    return value


def _ingredients(value: object) -> list[dict]:
    if not isinstance(value, list) or len(value) > MOST_LINES:
        raise bad_request("The ingredients must be a list of at most 100 lines.", "ingredients_bad")
    return [_ingredient(line) for line in value]


def _ingredient(line: object) -> dict:
    if not isinstance(line, dict):
        raise bad_request("Each ingredient needs an item, an amount per person and a unit.", "ingredients_bad")
    item = _short_text(checks.text(line, "item", "ingredient's name"), "item", "ingredient's name", LONGEST_NAME)
    amount = line.get("per_person")
    if (isinstance(amount, bool) or not isinstance(amount, (int, float))
            or not 0 < amount <= MOST_PER_PERSON or not math.isfinite(amount)):
        raise bad_request(f"The amount of {item} per person must be a number above zero.", "per_person_bad")
    unit = line.get("unit")
    if unit not in UNITS:
        raise bad_request(f"The unit for {item} must be g, ml or each.", "unit_bad")
    ingredient = {"item": item, "per_person": amount, "unit": unit}
    allergens = words(line.get("allergens"), "allergens")
    if allergens:
        ingredient["allergens"] = allergens
    return ingredient


def _variants(value: object, settings: ClubSettings) -> dict[str, list[dict]]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise bad_request("The variants must list ingredients under the name of each diet.", "variants_bad")
    variants = {}
    for name, ingredients in value.items():
        diet = diet_name(name, settings)
        if diet == NO_DIET:
            raise bad_request("The main ingredients already serve people with no diet.", "variants_bad")
        variants[diet] = _ingredients(ingredients)
        if not variants[diet]:
            raise bad_request(f"The {diet} variant needs at least one ingredient.", "variants_bad")
    return variants


def diet_name(value: object, settings: ClubSettings) -> str:
    name = value.strip().lower() if isinstance(value, str) else None
    if name not in settings.diets:
        raise bad_request(f"The diet must be one of: {', '.join(settings.diets)}.", "diet_unknown")
    return name


def words(value: object, label: str) -> list[str]:
    """A list of allergy words; missing or null is an empty list, and blanks are dropped."""
    if value is None:
        return []
    if (not isinstance(value, list) or len(value) > MOST_LINES
            or not all(isinstance(word, str) and len(word) <= LONGEST_WORD for word in value)):
        raise bad_request(f"The {label} must be a list of short words.", f"{label}_bad")
    return list(dict.fromkeys(" ".join(word.split()) for word in value if word.strip()))


def notes(value: object) -> str:
    if value is None:
        return ""
    if not isinstance(value, str) or len(value) > LONGEST_NOTES:
        raise bad_request("The notes must be text of at most 2000 letters.", "notes_bad")
    return value.strip()

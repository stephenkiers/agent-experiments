"""Reading the food values in a request body, refusing in plain words when one is wrong."""

from __future__ import annotations

import math

from . import checks
from .larder import UNITS, Ingredient
from .refusals import bad_request
from .settings import ClubSettings

LARGEST_AMOUNT = 1_000_000


def name(body: dict, key: str, label: str, required: bool) -> str | None:
    value = checks.text(body, key, label, required)
    if value is not None and not value:
        raise bad_request(f"Please give the {label}.", f"{key}_required")
    return value


def meal_kind(body: dict, settings: ClubSettings, required: bool) -> str | None:
    value = name(body, "kind", "kind of meal", required)
    if value is not None and value not in settings.meal_kinds:
        raise bad_request(f"The kind of meal must be one of: {', '.join(settings.meal_kinds)}.", "kind_bad")
    return value


def words(value: object, label: str) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(word, str) for word in value):
        raise bad_request(f"The {label} must be a list of words.", "words_bad")
    return list(dict.fromkeys(word.strip() for word in value if word.strip()))


def ingredients(value: object) -> list[Ingredient]:
    if not isinstance(value, list):
        raise bad_request("The ingredients must be a list.", "ingredients_bad")
    return [_ingredient(line) for line in value]


def _ingredient(line: object) -> Ingredient:
    if not isinstance(line, dict):
        raise bad_request("Each ingredient needs an item, an amount per person and a unit.", "ingredients_bad")
    item = name(line, "item", "name of each ingredient", required=True)
    amount = line.get("per_person")
    if (isinstance(amount, bool) or not isinstance(amount, (int, float)) or not 0 < amount <= LARGEST_AMOUNT
            or not math.isfinite(amount)):
        raise bad_request("The amount per person must be a number more than zero.", "per_person_bad")
    unit = line.get("unit")
    if unit not in UNITS:
        raise bad_request(f"The unit must be one of: {', '.join(UNITS)}.", "unit_bad")
    allergens = line.get("allergens")
    return Ingredient(item, amount, unit, [] if allergens is None else words(allergens, "allergens"))


def variants(value: object, settings: ClubSettings) -> dict[str, list[Ingredient]]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise bad_request("The variants must give a list of ingredients for each diet.", "variants_bad")
    for diet in value:
        if diet == "none" or diet not in settings.diets:
            others = ", ".join(d for d in settings.diets if d != "none")
            raise bad_request(f"A variant can be made for these diets: {others}.", "variant_diet_bad")
    return {diet: ingredients(lines) for diet, lines in value.items()}

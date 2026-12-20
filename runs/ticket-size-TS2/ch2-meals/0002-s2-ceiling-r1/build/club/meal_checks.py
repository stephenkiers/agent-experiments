"""Reading meals and diets from a request body, refusing in plain words when one is wrong."""

from __future__ import annotations

import math

from . import checks
from .meals import UNITS, Ingredient
from .refusals import bad_request
from .settings import ClubSettings

MOST_PER_PERSON = 1_000_000


def meal_changes(body: dict, settings: ClubSettings, new: bool) -> dict:
    """The fields of a meal given in `body`, checked. A new meal needs a name and a kind."""
    changes: dict = {}
    if new or "name" in body:
        name = checks.text(body, "name", "meal's name")
        if not name:
            raise bad_request("Please give the meal a name.", "name_required")
        changes["name"] = name
    if new or "kind" in body:
        kind = checks.text(body, "kind", "kind of meal")
        if kind not in settings.meal_kinds:
            raise bad_request(f"The kind of meal must be one of: {', '.join(settings.meal_kinds)}.", "kind_bad")
        changes["kind"] = kind
    if "ingredients" in body:
        changes["ingredients"] = _ingredients(body["ingredients"])
    if "variants" in body:
        changes["variants"] = _variants(body["variants"], settings)
    for role in ("cook", "shopper"):
        if role in body:
            value = body[role]
            if value is not None and (isinstance(value, bool) or not isinstance(value, int)):
                raise bad_request(f"The {role} must be given by their member number.", f"{role}_bad")
            changes[role] = value
    return changes


def diet(body: dict, settings: ClubSettings) -> tuple[str, list[str], str]:
    """A member's diet, allergies and notes; what is left out is cleared."""
    chosen = checks.text(body, "diet", "diet")
    known = ["none", *settings.diet_fallbacks]
    if chosen not in known:
        raise bad_request(f"The diet must be one of: {', '.join(known)}.", "diet_bad")
    allergies = _words(body.get("allergies"), "allergies")
    notes = checks.text(body, "notes", "note", required=False) or ""
    return chosen, allergies, notes


def _words(value: object, label: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(word, str) for word in value):
        raise bad_request(f"The {label} must be a list of words.", f"{label}_bad")
    return list(dict.fromkeys(" ".join(word.split()) for word in value if word.strip()))


def _ingredients(value: object) -> list[Ingredient]:
    if not isinstance(value, list) or not all(isinstance(entry, dict) for entry in value):
        raise bad_request("The ingredients must be a list, each with an item, an amount per person and a unit.",
                          "ingredients_bad")
    return [_ingredient(entry) for entry in value]


def _ingredient(entry: dict) -> Ingredient:
    item = " ".join((checks.text(entry, "item", "ingredient's name") or "").split())
    if not item:
        raise bad_request("Please give each ingredient a name.", "item_required")
    amount = entry.get("per_person")
    if (isinstance(amount, bool) or not isinstance(amount, (int, float))
            or not math.isfinite(amount) or not 0 <= amount <= MOST_PER_PERSON):
        raise bad_request(f"The amount of {item} per person must be a number of zero or more.", "per_person_bad")
    unit = entry.get("unit")
    if unit not in UNITS:
        raise bad_request(f"The unit for {item} must be one of: {', '.join(UNITS)}.", "unit_bad")
    return Ingredient(item, amount, unit, _words(entry.get("allergens"), "allergens"))


def _variants(value: object, settings: ClubSettings) -> dict[str, list[Ingredient]]:
    if not isinstance(value, dict):
        raise bad_request("The variants must give a list of ingredients for each diet.", "variants_bad")
    unknown = [name for name in value if name not in settings.diet_fallbacks]
    if unknown:
        raise bad_request(f"We do not know the diet {unknown[0]}.", "variants_bad")
    return {name: _ingredients(items) for name, items in value.items()}

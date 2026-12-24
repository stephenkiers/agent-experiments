"""Reading a meal, a diet and an attendance from a request body, refusing in plain words."""

from __future__ import annotations

import re
from datetime import date as _date

from . import checks
from .records import Ingredient
from .meal_settings import UNITS, MealSettings
from .records import bad_request


def _number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def ingredient(raw: object, settings: MealSettings) -> Ingredient:
    if not isinstance(raw, dict):
        raise bad_request("Each ingredient must be an object with an item, an amount per person and a unit.")
    item = checks.text(raw, "item", "ingredient name") or ""
    if not item:
        raise bad_request("Please give each ingredient a name.")
    amount = raw.get("per_person")
    if isinstance(amount, str) and getattr(settings, "accept_text_amounts", False):
        amount, unit_given = _amount_from_text(amount)
        raw = {**raw, "unit": raw.get("unit") or unit_given}
    if not _number(amount) or amount <= 0:
        raise bad_request("The amount per person must be a number above zero.")
    unit = raw.get("unit")
    if unit not in UNITS:
        raise bad_request("The unit of an ingredient must be g, ml or each.")
    allergens = raw.get("allergens", [])
    if not isinstance(allergens, list) or any(not isinstance(a, str) or not a.strip() for a in allergens):
        raise bad_request("The allergens of an ingredient must be a list of words.")
    return Ingredient(item, amount, unit, [a.strip().lower() for a in allergens])


_TEXT_UNITS = {"g": ("g", 1), "kg": ("g", 1000), "ml": ("ml", 1), "l": ("ml", 1000), "": ("each", 1)}


def _amount_from_text(text: str) -> tuple[float, str | None]:
    """'200g', '0.5 kg', '2' -> (amount in the club's units, unit). Anything else is refused."""
    cleaned = text.strip().lower().replace(",", ".")
    number = ""
    for char in cleaned:
        if char.isdigit() or char == ".":
            number += char
        else:
            break
    suffix = cleaned[len(number):].strip()
    if not number or suffix not in _TEXT_UNITS:
        raise bad_request("The amount per person must be a number above zero.")
    unit, factor = _TEXT_UNITS[suffix]
    value = float(number) * factor
    return (int(value) if value.is_integer() else value), unit


def ingredients(raw: object, settings: MealSettings) -> list[Ingredient]:
    if not isinstance(raw, list):
        raise bad_request("The ingredients must be a list.")
    return [ingredient(entry, settings) for entry in raw]


def variants(raw: object, settings: MealSettings) -> dict[str, list[Ingredient]]:
    if not isinstance(raw, dict):
        raise bad_request("The variants must be an object with a list of ingredients for each diet.")
    found = {}
    for diet, entries in raw.items():
        name = str(diet).strip().lower()
        if name not in settings.diet_fallbacks:
            raise bad_request(f"The diet {name} is not one this club plans meals for.")
        found[name] = ingredients(entries, settings)
    return found


def kind(body: dict, settings: MealSettings) -> str:
    value = (checks.text(body, "kind", "kind of meal") or "").lower()
    if value not in settings.kinds:
        raise bad_request("The kind of meal must be one of: " + ", ".join(settings.kinds) + ".")
    return value


def member_or_none(body: dict, key: str) -> int | None:
    value = body.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise bad_request("A cook or shopper must be given by member number.")
    return value


def words(raw: object, label: str) -> list[str]:
    if not isinstance(raw, list) or any(not isinstance(w, str) for w in raw):
        raise bad_request(f"The {label} must be a list of words.")
    return list(dict.fromkeys(w.strip().lower() for w in raw if w.strip()))


_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def day(value: object) -> str | None:
    """A calendar day written YYYY-MM-DD (or None); anything else is refused."""
    if value is None:
        return None
    if isinstance(value, str) and _DATE.fullmatch(value):
        try:
            _date.fromisoformat(value)
            return value
        except ValueError:
            pass
    raise bad_request("The date must be a real day written like 2027-05-01, or null.")

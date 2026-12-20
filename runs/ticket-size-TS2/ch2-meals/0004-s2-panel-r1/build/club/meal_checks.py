"""Reading meals and diets from request bodies, refusing in plain words when something is wrong."""

from __future__ import annotations

from . import checks
from .food import exact, has_place
from .meals import UNITS, Ingredient
from .records import ClubRecord, Trip
from .refusals import bad_request
from .settings import ClubSettings

LARGEST_AMOUNT = 1_000_000


def required_text(body: dict, key: str, label: str, required: bool = True) -> str | None:
    value = checks.text(body, key, label, required)
    if value == "":
        raise bad_request(f"Please give the {label}.", f"{key}_required")
    return value


def words(value: object, label: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(word, str) and word.strip() for word in value):
        raise bad_request(f"The {label} must be a list of words.", "words_bad")
    return list(dict.fromkeys(word.strip().lower() for word in value))


def ingredients(value: object) -> list[Ingredient]:
    if not isinstance(value, list):
        raise bad_request("The ingredients must be a list.", "ingredients_bad")
    return [_ingredient(entry) for entry in value]


def _ingredient(entry: object) -> Ingredient:
    if not isinstance(entry, dict):
        raise bad_request("Each ingredient needs an item, an amount per person and a unit.", "ingredients_bad")
    item = required_text(entry, "item", "name of each ingredient")
    amount = entry.get("per_person")
    is_number = isinstance(amount, (int, float)) and not isinstance(amount, bool)
    if not is_number or not 0 <= amount <= LARGEST_AMOUNT:
        raise bad_request(f"The amount of {item} per person must be a number of zero or more.", "per_person_bad")
    unit = entry.get("unit")
    if unit not in UNITS:
        raise bad_request(f"The unit for {item} must be g, ml or each.", "unit_bad")
    allergens = words(entry.get("allergens") or [], f"allergens in {item}")
    exact(amount)  # every accepted number can be added up exactly
    return Ingredient(item, amount, unit, allergens)


def variants(value: object, settings: ClubSettings) -> dict[str, list[Ingredient]]:
    if not isinstance(value, dict):
        raise bad_request("The variants must give a list of ingredients for each diet.", "variants_bad")
    found = {}
    for diet, listed in value.items():
        name = diet.strip().lower()
        if name not in settings.diet_fallbacks:
            raise bad_request(f"The club has no diet called {diet} to make a variant for.", "diet_unknown")
        found[name] = ingredients(listed)
    return found


def meal_fields(body: dict, record: ClubRecord, settings: ClubSettings, trip: Trip, new: bool) -> dict:
    """The meal's fields that the body gives, all checked before anything is changed."""
    fields = {}
    for key, label in (("name", "name of the meal"), ("kind", "kind of meal")):
        value = required_text(body, key, label, required=new)
        if value is not None:
            fields[key] = value
    if "ingredients" in body:
        fields["ingredients"] = ingredients(body["ingredients"])
    if "variants" in body:
        fields["variants"] = variants(body["variants"], settings)
    for job in ("cook", "shopper"):
        if job in body:
            fields[job] = _job_holder(body[job], job, record, trip)
    return fields


def _job_holder(value: object, job: str, record: ClubRecord, trip: Trip) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not has_place(record, trip, value):
        raise bad_request(f"The {job} must be a member who has a place on this trip.", f"{job}_not_going")
    return value


def diet_choice(body: dict, settings: ClubSettings) -> tuple[str, list[str] | None]:
    """The diet, and the allergies if given (None keeps those already recorded)."""
    diet = required_text(body, "diet", "diet").lower()
    if diet not in settings.diets:
        choices = ", ".join(settings.diets)
        raise bad_request(f"The diet must be one of these: {choices}.", "diet_unknown")
    checks.text(body, "notes", "notes", required=False)  # accepted but not kept: nobody may read them
    allergies = body.get("allergies")
    return diet, None if allergies is None else words(allergies, "allergies")

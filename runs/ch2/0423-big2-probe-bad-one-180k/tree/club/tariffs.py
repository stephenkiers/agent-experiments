"""Prices per person and the stock they come from.

A price row falls back along the chain in the settings when it has none of its own. The same item on
several rows is one line, added up and rounded up once; the settings give the step for each unit.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import ceil

from .meal_records import Diet, Ingredient, Meal, TripMeals
from .meal_settings import NO_DIET, MealSettings
from .records import ClubRecord, Trip


@dataclass(frozen=True)
class PriceRow:
    member_id: int
    diet: str
    allergies: tuple
    is_guest: bool = False


def price_rows(record: ClubRecord, trip: Trip, meal: Meal) -> list[PriceRow]:
    found = []
    for booking in trip.going:
        if booking.member_id in meal.skipped:
            continue
        own = record.diets.get(booking.member_id) or Diet()
        found.append(PriceRow(booking.member_id, own.diet, tuple(own.allergies)))
        for one in booking.guests:
            found.append(PriceRow(booking.member_id, one.get("diet") or "none", tuple(one.get("allergies") or ()), is_guest=True))
    return found


def price_of(meal: Meal, diet: str, settings: MealSettings) -> list[Ingredient]:
    """The variant for this diet, else for what it falls back to, else the main ingredients."""
    seen = set()
    current = diet
    while current and current not in seen:
        seen.add(current)
        if current in meal.variants:
            return meal.variants[current]
        current = settings.diet_fallbacks.get(current)
    return meal.ingredients


def tally_prices(people: list[PriceRow]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for person in people:
        counts[person.diet] = counts.get(person.diet, 0) + 1
    return counts


def rate_flags(people: list[PriceRow], meal: Meal, settings: MealSettings) -> list[dict]:
    """Allergies are a hard flag: an allergen in what a person would eat. Preferences never flag."""
    hit: dict[str, set] = {}
    for person in people:
        if not person.allergies:
            continue
        for ingredient in price_of(meal, person.diet, settings):
            for allergen in ingredient.allergens:
                if allergen.strip().lower() in person.allergies:
                    hit.setdefault(allergen.strip().lower(), set()).add((person.member_id, person.is_guest))
    return [{"allergen": allergen, "people": len(ids)} for allergen, ids in sorted(hit.items())]


def stock_levels(record: ClubRecord, trip: Trip, plan: TripMeals, settings: MealSettings) -> dict[str, dict]:
    """Key (item and unit) -> {"item", "unit", "quantity"}, summed over every meal, rounded up once."""
    totals: dict[str, Fraction] = {}
    names: dict[str, tuple[str, str]] = {}
    for meal in plan.meals:
        for person in price_rows(record, trip, meal):
            for ingredient in price_of(meal, person.diet, settings):
                totals[ingredient.key] = totals.get(ingredient.key, 0) + Fraction(str(ingredient.per_person))
                names.setdefault(ingredient.key, (ingredient.item.strip().lower(), ingredient.unit))
    return {key: {"item": names[key][0], "unit": names[key][1],
                  "quantity": _round_up(total, settings.steps[names[key][1]])}
            for key, total in sorted(totals.items(), key=lambda pair: pair[0]) if total > 0}


def _round_up(total: Fraction, step: float) -> float:
    quantity = ceil(total / Fraction(str(step))) * Fraction(str(step))
    return int(quantity) if quantity.denominator == 1 else float(quantity)


def top_up(needs: dict[str, dict], bought: dict[str, float]) -> dict[str, dict]:
    """What is needed beyond what was bought. A smaller headcount never asks for anything back."""
    return {key: {**line, "quantity": _minus(line["quantity"], bought.get(key, 0))}
            for key, line in needs.items() if line["quantity"] > bought.get(key, 0)}


def _minus(a: float, b: float) -> float:
    result = Fraction(str(a)) - Fraction(str(b))
    return int(result) if result.denominator == 1 else float(result)


def lines(items: dict[str, dict]) -> list[dict]:
    return sorted(({"item": v["item"], "quantity": v["quantity"], "unit": v["unit"]} for v in items.values()),
                  key=lambda line: (line["item"], line["unit"]))

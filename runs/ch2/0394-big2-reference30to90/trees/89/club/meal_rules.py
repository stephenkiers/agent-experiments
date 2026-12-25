"""The meal rules, with no web and no storage: who is eating, what they eat, what to buy.

- Who eats a meal: everyone with a place on the trip (a member's guest included), not the people
  waiting, and not anyone who said they are out of that meal.
- A person eats the variant for their diet; a diet with no variant of its own falls back along the
  chain in the settings (a vegetarian may eat a vegan dish, a vegan never eats a vegetarian one), and then
  to the main ingredients.
- The same item on several meals is one line on the shopping list, added up and rounded up once.
  The settings give the rounding step for each unit.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import ceil

from .meal_records import Diet, Ingredient, Meal, TripMeals
from .meal_settings import MealSettings
from .records import ClubRecord, Trip


@dataclass(frozen=True)
class Eater:
    member_id: int
    diet: str
    allergies: tuple
    is_guest: bool = False
    number: int = 0  # which guest of the member, counting from 1


def eaters(record: ClubRecord, trip: Trip, meal: Meal) -> list[Eater]:
    return [eater for eater in eaters_going(record, trip) if eater.member_id not in meal.skipped]


def eaters_going(record: ClubRecord, trip: Trip) -> list[Eater]:
    """Everyone going, guests included, with what each eats and must avoid."""
    found = []
    for booking in trip.going:
        own = record.diets.get(booking.member_id) or Diet()
        found.append(Eater(booking.member_id, own.diet, tuple(own.allergies)))
        for number, guest in enumerate(booking.guests, 1):
            found.append(Eater(booking.member_id, guest.diet, tuple(guest.allergies), is_guest=True, number=number))
    return found


def ingredients_for(meal: Meal, diet: str, settings: MealSettings) -> list[Ingredient]:
    """The variant for this diet, else for what it falls back to, else the main ingredients."""
    seen = set()
    current = diet
    while current and current not in seen:
        seen.add(current)
        if current in meal.variants:
            return meal.variants[current]
        current = settings.diet_fallbacks.get(current)
    return meal.ingredients


def diet_counts(people: list[Eater]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for person in people:
        counts[person.diet] = counts.get(person.diet, 0) + 1
    return counts


def cooking_summary(people: list[Eater]) -> str:
    """What a cook needs: how many eat, how many of each diet, and what to avoid. No names."""
    allergies = {" ".join(word.split()) for person in people for word in person.allergies}
    return "\n".join([f"Eating: {len(people)}",
                      *(f"{diet}: {count}" for diet, count in sorted(diet_counts(people).items())),
                      "Allergies: " + (", ".join(sorted(allergies - {""})) or "none")])


def allergy_flags(people: list[Eater], meal: Meal, settings: MealSettings) -> list[dict]:
    """Allergies are a hard flag: an allergen in what a person would eat. Preferences never flag."""
    hit: dict[str, set] = {}
    for person in people:
        if not person.allergies:
            continue
        for ingredient in ingredients_for(meal, person.diet, settings):
            for allergen in ingredient.allergens:
                if allergen.strip().lower() in person.allergies:
                    hit.setdefault(allergen.strip().lower(), set()).add((person.member_id, person.is_guest, person.number))
    return [{"allergen": allergen, "people": len(who)} for allergen, who in sorted(hit.items())]


def shopping_needs(record: ClubRecord, trip: Trip, plan: TripMeals, settings: MealSettings) -> dict[str, dict]:
    """Key (item and unit) -> {"item", "unit", "quantity"}, summed over every meal, rounded up once."""
    totals: dict[str, Fraction] = {}
    names: dict[str, tuple[str, str]] = {}
    for meal in plan.meals:
        for person in eaters(record, trip, meal):
            for ingredient in ingredients_for(meal, person.diet, settings):
                totals[ingredient.key] = totals.get(ingredient.key, Fraction(0)) + Fraction(str(ingredient.per_person))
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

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

from .records import Diet, Ingredient, Meal, TripMeals
from .meal_settings import NO_DIET, MealSettings
from .records import ClubRecord, Trip


@dataclass(frozen=True)
class Eater:
    member_id: int
    diet: str
    allergies: tuple
    is_guest: bool = False


def in_order(meals: list[Meal]) -> list[Meal]:
    """Meals with a date first, the earliest day first, then those without; each in the order added."""
    return sorted(meals, key=lambda meal: (meal.date is None, meal.date or ""))


def eaters(record: ClubRecord, trip: Trip, meal: Meal) -> list[Eater]:
    found = []
    for booking in trip.going:
        if booking.member_id in meal.skipped:
            continue
        own = record.diets.get(booking.member_id) or Diet()
        found.append(Eater(booking.member_id, own.diet, tuple(own.allergies)))
        if booking.guest_name:
            found.append(Eater(booking.member_id, booking.guest_diet or NO_DIET, tuple(booking.guest_allergies),
                               is_guest=True))
    return found


def brief_text(people: list[Eater]) -> str:
    """What a cook needs: how many eat, how many of each diet, and the allergy words. Never who."""
    lines = [f"Eating: {len(people)}"]
    lines += [f"{diet}: {count}" for diet, count in sorted(allergy_counts(people).items())]
    words = sorted({allergy for person in people for allergy in person.allergies})
    lines.append("Allergies: " + (", ".join(words) if words else "none"))
    return "\n".join(lines)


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


def allergy_counts(people: list[Eater]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for person in people:
        counts[person.diet] = counts.get(person.diet, 0) + 1
    return counts


def allergy_flags(people: list[Eater], meal: Meal, settings: MealSettings) -> list[dict]:
    """Allergies are a hard flag: an allergen in what a person would eat. Preferences never flag."""
    hit: dict[str, set] = {}
    for person in people:
        if not person.allergies:
            continue
        for ingredient in ingredients_for(meal, person.diet, settings):
            for allergen in ingredient.allergens:
                if allergen.strip().lower() in person.allergies:
                    hit.setdefault(allergen.strip().lower(), set()).add(person.member_id)
    return [{"allergen": allergen, "people": len(ids)} for allergen, ids in sorted(hit.items())]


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


def scale_for_headcount(meal: Meal, headcount: int) -> list[dict]:
    """The meal's main ingredients for a given number of people, as the cook's card shows them."""
    return [{"item": i.item, "unit": i.unit, "quantity": _minus(i.per_person * headcount, 0)}
            for i in meal.ingredients]


def shopping_by_meal(record: ClubRecord, trip: Trip, plan: TripMeals, settings: MealSettings) -> list[dict]:
    """The shopping list split by meal, for clubs where each cook shops for their own meal."""
    found = []
    for meal in plan.meals:
        single = TripMeals([meal], plan.next_id)
        found.append({"meal_id": meal.id, "name": meal.name, "shopper": meal.shopper,
                      "items": lines(shopping_needs(record, trip, single, settings))})
    return found


def cost_per_head(record: ClubRecord, trip: Trip, plan: TripMeals) -> int:
    """Food costs (from the trip's ledger, costs whose description mentions food) per person eating."""
    ledger = record.ledgers.get(trip.id)
    if ledger is None:
        return 0
    food = sum(cost.amount_pence for cost in ledger.costs
               if any(word in cost.description.lower() for word in ("food", "shopping", "groceries")))
    heads = 0
    for meal in plan.meals:
        count = 0
        for booking in trip.going:
            if booking.member_id in meal.skipped:
                continue
            count += 1
            if booking.guest_name:
                count += 1
        heads = max(heads, count)
    return food // heads if heads else 0

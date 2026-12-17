"""The sums about food: who eats a meal, which dish each gets, allergy flags and the shopping.

Nothing here changes anything; it only works things out from the records as they stand.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

from .allergens import dish_contains, normalise
from .food_records import NO_DIET, FoodNeeds, Meal
from .records import ClubRecord, Trip
from .settings import ClubSettings


@dataclass
class Eater:
    """One seat at the table: a member, or a member's guest."""

    member_id: int
    name: str
    needs: FoodNeeds
    recorded: bool      # False when nobody has told us their needs
    guest: bool = False


def seats(record: ClubRecord, trip: Trip) -> list[Eater]:
    """Everyone with a place: members and their guests, never the waiting list."""
    found = []
    for booking in trip.going:
        member = record.member(booking.member_id)
        name = member.name if member else "Former member"
        needs = record.food_needs.get(booking.member_id)
        found.append(Eater(booking.member_id, name, needs or FoodNeeds(), needs is not None))
        if booking.guest_name:
            guest = booking.guest_needs
            found.append(Eater(booking.member_id, booking.guest_name,
                               FoodNeeds.from_dict(guest) if guest else FoodNeeds(), guest is not None, True))
    return found


def eaters(record: ClubRecord, trip: Trip, meal: Meal) -> list[Eater]:
    """A guest follows their member in or out of a meal."""
    return [eater for eater in seats(record, trip) if eater.member_id not in meal.skipping]


def dish_for(meal: Meal, diet: str, settings: ClubSettings) -> list[dict]:
    """The variant for this diet, else for one it may fall back to, else the main ingredients."""
    tried = set()
    while diet and diet != NO_DIET and diet not in tried:
        if diet in meal.variants:
            return meal.variants[diet]
        tried.add(diet)
        diet = settings.diet_fallbacks.get(diet)
    return meal.ingredients


def diet_counts(at_table: list[Eater]) -> dict[str, int]:
    return dict(Counter(eater.needs.diet for eater in at_table))


def allergy_flags(meal: Meal, at_table: list[Eater], settings: ClubSettings) -> list[dict]:
    """How many people's own dish holds something they are allergic to. Counts, never names."""
    counts: Counter = Counter()
    for eater in at_table:
        dish = dish_for(meal, eater.needs.diet, settings)
        counts.update({normalise(allergy) for allergy in eater.needs.allergies
                       if dish_contains(dish, allergy, settings.allergy_synonyms)})
    return [{"allergen": allergen, "count": count} for allergen, count in sorted(counts.items())]


def shopping_need(record: ClubRecord, trip: Trip, settings: ClubSettings) -> dict[str, dict]:
    """What to buy for the whole trip: each line added up first, then rounded up once."""
    totals: dict[str, dict] = {}
    for meal in trip.meals:
        for eater in eaters(record, trip, meal):
            for ingredient in dish_for(meal, eater.needs.diet, settings):
                key = f"{ingredient['unit']}|{normalise(ingredient['item'])}"
                line = totals.setdefault(key, {"item": ingredient["item"], "quantity": 0,
                                               "unit": ingredient["unit"]})
                line["quantity"] += ingredient["per_person"]
    for line in totals.values():
        step = settings.shopping_steps[line["unit"]]
        line["quantity"] = _tidy(math.ceil(line["quantity"] / step - 1e-9) * step)
    return {key: line for key, line in totals.items() if line["quantity"] > 0}


def top_up(need: dict[str, dict], bought: dict[str, dict]) -> list[dict]:
    """What is needed beyond what has been bought."""
    extra = []
    for key, line in need.items():
        short = line["quantity"] - bought.get(key, {}).get("quantity", 0)
        if short > 1e-9:
            extra.append({**line, "quantity": _tidy(short)})
    return extra


def _tidy(number: float) -> int | float:
    number = round(number, 6)
    return int(number) if number == int(number) else number

"""Who eats what: diets and variants, allergy matching, headcounts and shopping quantities.

Pure sums over the records; nothing here changes anything or sends anything.

- An eater gets their diet's variant; failing that the first variant their diet may fall back to
  (`diet_fallbacks`); failing that the main ingredients.
- Guests have no diet on record, so they eat the main ingredients, and they follow their host.
- Only allergies ever flag a meal. An ingredient is checked by its listed allergens *and* its name.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from fractions import Fraction

from .records import ClubRecord, Diet, Line, Meal, Trip, line_key
from .settings import ClubSettings

NO_DIET = "none"
UNITS = ("g", "ml", "each")

# Different words for the same thing, all written in the singular.
SAME_AS = {"groundnut": "peanut", "tree nut": "nut", "soya": "soy", "yogurt": "yoghurt", "dairy": "milk"}
# What an allergy also rules out. Deliberately cautious: a false alarm is better than a missed one.
ALSO_COVERS = {
    "nut": ("peanut", "almond", "walnut", "hazelnut", "cashew", "pecan", "pistachio", "macadamia"),
    "peanut": ("nut",),
    "milk": ("cheese", "yoghurt"),
    "gluten": ("wheat", "barley", "rye"),
    "shellfish": ("prawn", "shrimp", "crab", "lobster", "mussel"),
}


# ----- allergies ----------------------------------------------------------------------------------

def _singular(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith("oes"):
        return word[:-2]
    if len(word) > 2 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def allergen_name(text: str) -> str:
    """The one way an allergen is written, so 'Peanuts' and 'groundnut' are both 'peanut'."""
    words = " ".join(_singular(word) for word in re.findall(r"\w+", text.lower()))
    return SAME_AS.get(words, words)


def _words(text: str) -> str:
    """Text as padded, singular, standard words, ready to search for whole words."""
    words = (_singular(word) for word in re.findall(r"\w+", text.lower()))
    return f" {' '.join(SAME_AS.get(word, word) for word in words)} "


def contains(ingredient: dict, allergen: str) -> bool:
    """Whether an ingredient, by its tags or its name, holds an allergen (in standard form)."""
    wanted = (allergen, *ALSO_COVERS.get(allergen, ()))
    tags = {allergen_name(tag) for tag in ingredient.get("allergens", [])}
    name = _words(ingredient["item"])
    return any(word in tags or f" {word} " in name for word in wanted)


# ----- who is eating, and what ----------------------------------------------------------------------

@dataclass(frozen=True)
class Eater:
    member_id: int | None       # None for a guest
    diet: str
    allergies: tuple[str, ...]


def eaters(record: ClubRecord, trip: Trip, meal: Meal, settings: ClubSettings) -> list[Eater]:
    """One per seat of the going bookings, leaving out those who are skipping this meal."""
    found = []
    for booking in trip.going:
        if booking.member_id in meal.skipping:
            continue
        diet = record.diets.get(booking.member_id) or Diet()
        name = diet.diet if diet.diet in settings.diets else NO_DIET
        allergies = tuple(dict.fromkeys(filter(None, map(allergen_name, diet.allergies))))
        found.append(Eater(booking.member_id, name, allergies))
        if booking.guest_name:
            found.append(Eater(None, NO_DIET, ()))
    return found


def ingredients_for(meal: Meal, diet: str, settings: ClubSettings) -> list[dict]:
    if diet in meal.variants:
        return meal.variants[diet]
    queue = list(settings.diet_fallbacks.get(diet, ()))
    seen = {diet}
    while queue:
        other = queue.pop(0)
        if other in seen:
            continue
        if other in meal.variants:
            return meal.variants[other]
        seen.add(other)
        queue.extend(settings.diet_fallbacks.get(other, ()))
    return meal.ingredients


def allergy_counts(meal: Meal, eating: list[Eater], settings: ClubSettings) -> dict[str, int]:
    """For each allergen, how many eaters would be served something holding it."""
    counts: dict[str, int] = {}
    for eater in eating:
        served = ingredients_for(meal, eater.diet, settings)
        for allergen in eater.allergies:
            if any(contains(ingredient, allergen) for ingredient in served):
                counts[allergen] = counts.get(allergen, 0) + 1
    return dict(sorted(counts.items()))


def diet_counts(eating: list[Eater]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for eater in eating:
        counts[eater.diet] = counts.get(eater.diet, 0) + 1
    return counts


# ----- shopping -------------------------------------------------------------------------------------

LineKey = tuple[str, str]       # (item in lower case, unit)


def amounts_needed(record: ClubRecord, trip: Trip, settings: ClubSettings) -> dict[LineKey, Line]:
    """Each line added up over every meal, then rounded up once to the pack step."""
    lines: dict[LineKey, Line] = {}
    for meal in trip.meals:
        for eater in eaters(record, trip, meal, settings):
            for ingredient in ingredients_for(meal, eater.diet, settings):
                key = line_key(ingredient["item"], ingredient["unit"])
                line = lines.setdefault(key, Line(ingredient["item"], ingredient["unit"], Fraction(0)))
                line.quantity += Fraction(str(ingredient["per_person"]))
    for line in lines.values():
        line.quantity = round_up(line.quantity, line.unit, settings)
    return lines


def round_up(quantity: Fraction, unit: str, settings: ClubSettings) -> Fraction:
    step = Fraction(str(settings.shopping_steps[unit]))
    return math.ceil(quantity / step) * step


def top_ups(needed: dict[LineKey, Line], bought: dict[LineKey, Line],
            settings: ClubSettings) -> dict[LineKey, Line]:
    """What is still to buy on top of what was bought."""
    short = {}
    for key, line in needed.items():
        have = bought[key].quantity if key in bought else Fraction(0)
        if line.quantity > have:
            short[key] = Line(line.item, line.unit, round_up(line.quantity - have, line.unit, settings))
    return short


def plain_number(quantity: Fraction) -> int | float:
    return int(quantity) if quantity.denominator == 1 else float(quantity)

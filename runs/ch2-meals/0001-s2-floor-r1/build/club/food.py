"""Food on trips: meals, diets, the shopping list and allergy warnings.

- Everyone with a place eats, guests included; people waiting do not. A cancelled trip feeds nobody.
- An ingredient goes to everyone unless it names `diets`, so one meal can hold, say, chicken for
  "none" and tofu for "vegetarian" and "vegan".
- The club holds no diet for guests. They are counted as "none" and pointed out to organisers.
- Allergy warnings err towards warning, but they only compare words: an ingredient whose allergens
  were never entered can slip through. Organisers can always see everyone's allergies as written.
"""

from __future__ import annotations

import math
import re

from . import checks
from .records import DIETS, UNITS, ClubRecord, Diet, Ingredient, Meal, Member, Trip
from .refusals import bad_request

LARGEST_PER_PERSON = 1_000_000

# Words that also cover other words. Kept short on purpose; add to it when the club needs to.
ALSO_COVERS = {
    "nut": ("peanut", "almond", "cashew", "hazelnut", "walnut", "pecan", "pistachio"),
    "dairy": ("milk",),
    "milk": ("dairy",),
    "gluten": ("wheat", "barley", "rye"),
}


# ----- reading requests -----------------------------------------------------------------------

def read_diet(body: dict, current: Diet) -> Diet:
    """Allergies and notes left out stay as they were, so nobody loses an allergy by accident."""
    diet = checks.text(body, "diet", "diet")
    if diet not in DIETS:
        raise bad_request("The diet must be none, vegetarian or vegan.", "diet_bad")
    allergies = checks.words(body, "allergies", "allergies")
    notes = checks.text(body, "notes", "notes", required=False)
    return Diet(diet, current.allergies if allergies is None else allergies,
                current.notes if notes is None else notes)


def read_meal(body: dict, partial: bool = False) -> dict:
    """The meal fields given in `body`; with `partial`, any of them may be left out."""
    fields = {}
    for key, label in (("name", "meal's name"), ("kind", "kind of meal")):
        value = checks.text(body, key, label, required=not partial)
        if value is not None:
            if not value:
                raise bad_request(f"Please give the {label}.", f"{key}_required")
            fields[key] = value
    if body.get("ingredients") is not None:
        if not isinstance(body["ingredients"], list):
            raise bad_request("The ingredients must be a list.", "ingredients_bad")
        fields["ingredients"] = [_read_ingredient(item) for item in body["ingredients"]]
    return fields


def _read_ingredient(data: object) -> Ingredient:
    if not isinstance(data, dict):
        raise bad_request("Each ingredient needs an item, an amount per person and a unit.", "ingredient_bad")
    item = checks.text(data, "item", "name of each ingredient")
    if not item:
        raise bad_request("Please give the name of each ingredient.", "item_required")
    amount = data.get("per_person")
    if (isinstance(amount, bool) or not isinstance(amount, (int, float))
            or not 0 < amount <= LARGEST_PER_PERSON):  # also turns away NaN and Infinity
        raise bad_request(f"The amount of {item} per person must be a number above zero.", "per_person_bad")
    unit = data.get("unit")
    if unit not in UNITS:
        raise bad_request(f"The unit for {item} must be g, ml or each.", "unit_bad")
    diets = checks.words(data, "diets", "diets for an ingredient") or []
    if any(diet not in DIETS for diet in diets):
        raise bad_request(f"The diets for {item} can only be none, vegetarian or vegan.", "diets_bad")
    return Ingredient(item, amount, unit, checks.words(data, "allergens", "allergens") or [], diets)


# ----- who eats -------------------------------------------------------------------------------

def headcount(trip: Trip) -> int:
    return 0 if trip.cancelled else trip.places_taken()


def diet_counts(record: ClubRecord, trip: Trip) -> dict[str, int]:
    """How many of those eating follow each diet. Guests count as "none"."""
    counts = dict.fromkeys(DIETS, 0)
    if trip.cancelled:
        return counts
    for booking in trip.going:
        counts[record.diet_of(booking.member_id).diet] += 1
        counts["none"] += booking.seats - 1
    return counts


def who_eats(record: ClubRecord, trip: Trip) -> dict:
    """For organisers: each person eating, what they can eat, and the guests to ask."""
    people, guests = [], []
    for booking in [] if trip.cancelled else trip.going:
        member = record.member(booking.member_id)
        name = member.name if member else "Former member"
        people.append({"member_id": booking.member_id, "name": name,
                       **record.diet_of(booking.member_id).to_dict()})
        if booking.guest_name:
            guests.append({"name": booking.guest_name, "guest_of": name})
    return {"headcount": headcount(trip), "counts": diet_counts(record, trip),
            "people": people, "guests_to_ask": guests}


def meal_view(record: ClubRecord, trip: Trip, meal: Meal, viewer: Member) -> dict:
    """Organisers see who is at risk; a member sees only what touches their own allergies."""
    view = {**meal.to_dict(), "headcount": headcount(trip)}
    if viewer.organiser:
        view["counts"] = diet_counts(record, trip)
        view["warnings"] = [
            {"member_id": member.id, "name": member.name, "allergy": allergy, "item": item}
            for member, allergy, item in _clashes(record, trip, meal)]
    else:
        mine = record.diet_of(viewer.id).allergies
        view["your_warnings"] = [{"allergy": allergy, "item": ingredient.item}
                                 for ingredient in meal.ingredients for allergy in mine
                                 if _clashes_with(allergy, ingredient)]
    return view


# ----- shopping -------------------------------------------------------------------------------

def shopping_list(record: ClubRecord, trip: Trip) -> list[dict]:
    """All the trip's meals added up: one line for each item and unit."""
    counts = diet_counts(record, trip)
    totals: dict[tuple[str, str], list] = {}
    for meal in trip.meals:
        for ingredient in meal.ingredients:
            eaters = sum(counts[diet] for diet in ingredient.diets or DIETS)
            key = (" ".join(ingredient.item.split()).casefold(), ingredient.unit)
            line = totals.setdefault(key, [ingredient.item, 0])
            line[1] += ingredient.per_person * eaters
    return [{"item": item, "quantity": _to_buy(amount, unit), "unit": unit}
            for (_, unit), (item, amount) in sorted(totals.items()) if amount > 0]


def _to_buy(amount: float, unit: str) -> float:
    amount = round(amount, 6)  # drop floating-point noise before rounding up
    if unit == "each":
        return math.ceil(amount)  # nobody sells part of an egg
    return int(amount) if amount == int(amount) else round(amount, 2)


# ----- allergies ------------------------------------------------------------------------------

def new_allergy_warnings(record: ClubRecord, trip: Trip) -> list[str]:
    """Lines for clashes the contacts have not yet heard of, noting them as told.

    Clashes that have gone away are forgotten, so one that comes back is told again.
    """
    current = {}
    for meal in trip.meals:
        for member, allergy, item in _clashes(record, trip, meal):
            key = f"{member.id}:{meal.id}:{allergy}:{item.casefold()}"
            current[key] = f"- {member.name} is allergic to {allergy}: {item} in {meal.name} ({meal.kind})"
    new = [line for key, line in current.items() if key not in trip.allergy_warnings_sent]
    trip.allergy_warnings_sent = list(current)
    return new


def _clashes(record: ClubRecord, trip: Trip, meal: Meal) -> list[tuple[Member, str, str]]:
    """(member, allergy, item) for everyone eating. Diets are ignored: food gets shared."""
    found = []
    for booking in [] if trip.cancelled else trip.going:
        member = record.member(booking.member_id)
        if member is None:
            continue
        for allergy in record.diet_of(member.id).allergies:
            found += [(member, allergy, ingredient.item)
                      for ingredient in meal.ingredients if _clashes_with(allergy, ingredient)]
    return found


def _clashes_with(allergy: str, ingredient: Ingredient) -> bool:
    wanted = _singular_words(allergy)
    if not wanted:
        return False
    covered = [wanted] + [[other] for word in wanted for other in ALSO_COVERS.get(word, ())]
    item = _singular_words(ingredient.item)
    for allergen in map(_singular_words, ingredient.allergens):
        if any(_within(words, allergen) or _within(allergen, words) for words in covered):
            return True
    return any(_within(words, item) for words in covered)


def _singular_words(text: str) -> list[str]:
    """'Tree nuts' -> ['tree', 'nut']. Rough, but applied to both sides of every comparison."""
    words = []
    for word in re.findall(r"\w+", text.casefold()):
        if word.endswith("ies") and len(word) > 4:
            word = word[:-3] + "y"
        elif word.endswith("oes"):
            word = word[:-2]
        elif word.endswith("s") and not word.endswith("ss") and len(word) > 3:
            word = word[:-1]
        words.append(word)
    return words


def _within(part: list[str], whole: list[str]) -> bool:
    return bool(part) and any(whole[i:i + len(part)] == part for i in range(len(whole) - len(part) + 1))


# ----- the reminder ---------------------------------------------------------------------------

def food_reminder(diet: Diet) -> str:
    """The paragraph a reminder carries when the trip has meals."""
    kind = "no special diet" if diet.diet == "none" else diet.diet
    allergies = ", ".join(diet.allergies) or "none"
    return (f"Food is planned for this trip. We have you down as: {kind}; allergies: {allergies}. "
            "If that is wrong, or your guest has needs, please update your diet or tell the organisers."
            "\n\n")

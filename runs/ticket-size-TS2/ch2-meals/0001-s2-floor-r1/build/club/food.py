"""Who eats what on a trip, what clashes, and what to buy. Nothing here changes any record.

Everyone with a place eats every meal, guests included. Where a dish has alternatives, someone who
cannot eat it is given the first alternative they can eat; if there is none they stay on the main
dish, and a warning says so. We do not know what guests can eat, so they stay on the main dish.

Allergy words are matched loosely, because a missed clash is far worse than a needless warning:
capitals and plurals are ignored, "nuts" covers every kind of nut, "dairy" means milk, and an
ingredient whose *name* mentions an allergy is warned about even if nobody tagged it.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from .records import ClubRecord, Meal, Member, Trip

DIETS = ("none", "vegetarian", "vegan")  # from least to most strict
UNITS = ("g", "ml", "each")
SAME_AS = {"dairy": "milk"}


@dataclass
class Eater:
    member: Member           # for a guest, the member who is bringing them
    guest_name: str | None = None

    @property
    def is_guest(self) -> bool:
        return self.guest_name is not None

    @property
    def name(self) -> str:
        return self.guest_name or self.member.name

    @property
    def diet(self) -> str | None:
        return None if self.is_guest else self.member.diet

    @property
    def allergies(self) -> list[str]:
        return [] if self.is_guest else self.member.allergies


@dataclass
class Serving:
    meal: Meal
    eaters: list[Eater]


def share_out(record: ClubRecord, trip: Trip) -> list[Serving]:
    """Every meal of the trip with the people it is for. A cancelled trip feeds nobody."""
    eaters = [] if trip.cancelled else _people_going(record, trip)
    servings = {meal.id: Serving(meal, []) for meal in trip.meals}
    for main in (meal for meal in trip.meals if meal.instead_of is None):
        dishes = [main] + [meal for meal in trip.meals if meal.instead_of == main.id]
        for eater in eaters:
            dish = next((dish for dish in dishes if can_eat(eater, dish)), main)
            servings[dish.id].eaters.append(eater)
    return list(servings.values())


def _people_going(record: ClubRecord, trip: Trip) -> list[Eater]:
    eaters = []
    for booking in trip.going:
        member = record.member(booking.member_id)
        if member is None:
            continue
        eaters.append(Eater(member))
        if booking.guest_name:
            eaters.append(Eater(member, booking.guest_name))
    return eaters


def can_eat(eater: Eater, meal: Meal) -> bool:
    return suits_diet(eater, meal) and not any(_tagged(allergy, meal) for allergy in eater.allergies)


def suits_diet(eater: Eater, meal: Meal) -> bool:
    return DIETS.index(meal.suits) >= DIETS.index(eater.diet or "none")


def _words(phrase: str) -> set[str]:
    words = re.findall(r"\w+", phrase.casefold())
    words = [word[:-1] if len(word) > 2 and word.endswith("s") and not word.endswith("ss") else word
             for word in words]
    return {SAME_AS.get(word, word) for word in words}


def _covers(allergy: str, phrase: str) -> bool:
    wanted, found = _words(allergy), _words(phrase)
    if not wanted or not found:
        return False
    if "nut" in wanted and any(word.endswith("nut") for word in found):
        return True
    return wanted <= found


def _tagged(allergy: str, meal: Meal) -> bool:
    return any(_covers(allergy, tag) or _covers(tag, allergy)
               for ingredient in meal.ingredients for tag in ingredient.allergens)


def allergy_clashes(servings: list[Serving]) -> dict[str, str]:
    """A plain sentence for each person down to eat something they may be allergic to, keyed so
    that the same clash can be recognised again."""
    clashes = {}
    for serving in servings:
        meal = serving.meal
        for eater in serving.eaters:
            for allergy in eater.allergies:
                if _tagged(allergy, meal):
                    found = f"which is in {meal.name} ({meal.kind})"
                elif any(_covers(allergy, ingredient.item) for ingredient in meal.ingredients):
                    found = f"and an ingredient name in {meal.name} ({meal.kind}) suggests it may contain it"
                else:
                    continue
                clashes[f"{eater.member.id}:{meal.id}:{allergy.casefold()}"] = (
                    f"{eater.name} is allergic to {allergy}, {found}.")
    return clashes


def warnings(serving: Serving) -> list[str]:
    """Everything an organiser should check about one dish."""
    meal = serving.meal
    found = list(allergy_clashes([serving]).values())
    for eater in serving.eaters:
        if eater.is_guest:
            found.append(f"{eater.name} is {eater.member.name}'s guest, so please ask what they can eat.")
        elif not suits_diet(eater, meal):
            found.append(f"{eater.name} is {eater.diet}, and {meal.name} is not marked as {eater.diet}.")
    return found


def shopping_list(servings: list[Serving]) -> list[dict]:
    """The total of each item in each unit. Items are the same if their names differ only in
    capitals or spacing. Things bought singly are rounded up to whole ones."""
    totals: dict[tuple[str, str], list] = {}
    for serving in servings:
        for ingredient in serving.meal.ingredients:
            name = " ".join(ingredient.item.split())
            total = totals.setdefault((name.casefold(), ingredient.unit), [name, 0])
            total[1] += ingredient.per_person * len(serving.eaters)
    items = []
    for (_, unit), (name, quantity) in sorted(totals.items()):
        quantity = round(quantity, 3)  # hides binary fractions such as 0.30000000000000004
        if unit == "each":
            quantity = math.ceil(quantity)
        elif quantity == int(quantity):
            quantity = int(quantity)
        if quantity:
            items.append({"item": name, "quantity": quantity, "unit": unit})
    return items

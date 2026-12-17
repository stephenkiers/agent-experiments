"""The club's rules for food on a trip: who eats which dish, what to buy, and who must be told.

- A meal is for everyone with a place, less those who skip it. A guest follows their member and,
  having no diet on record, eats the main dish.
- A diet eats its own variant, else the variant of its fallback diet, else the main dish.
- Shopping adds the same item and unit across meals, then rounds up to the pack size.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import timedelta

from . import notices as tell
from .membership import active_organiser
from .notices import Notice
from .places import TripPlaces
from .records import BoughtLine, ClubRecord, Diet, Ingredient, Meal, Trip
from .settings import ClubSettings

# A trip may last some days, so allergy warnings carry on this long after it starts.
ALLERGY_WATCH = timedelta(days=7)


@dataclass
class Eater:
    member_id: int | None  # None for a guest
    diet: Diet


def eaters(record: ClubRecord, trip: Trip, meal: Meal) -> list[Eater]:
    found = []
    for booking in trip.going:
        if booking.member_id in meal.skips:
            continue
        found.append(Eater(booking.member_id, record.diet_of(booking.member_id)))
        if booking.guest_name:
            found.append(Eater(None, Diet()))
    return found


def dish_for(meal: Meal, diet: str, settings: ClubSettings) -> list[Ingredient]:
    tried = set()
    while diet is not None and diet not in tried:
        if diet in meal.variants:
            return meal.variants[diet]
        tried.add(diet)
        diet = settings.diet_fallbacks.get(diet)
    return meal.ingredients


def allergy_conflicts(record: ClubRecord, trip: Trip, meal: Meal, settings: ClubSettings) -> dict[str, int]:
    """Each allergen that reaches someone allergic to it, with how many people it reaches."""
    people: dict[str, int] = {}
    for eater in eaters(record, trip, meal):
        served = {word for each in dish_for(meal, eater.diet.diet, settings) for word in each.allergens}
        for word in served.intersection(eater.diet.allergies):
            people[word] = people.get(word, 0) + 1
    return dict(sorted(people.items()))


def line_key(item: str, unit: str) -> tuple[str, str]:
    """Case and spaces in an item's name make no difference."""
    return "".join(item.split()).casefold(), unit


def tidy(number: float) -> float:
    """A quantity without floating-point crumbs, whole where it can be."""
    number = round(number, 6)
    return int(number) if number == int(number) else number


def needed(record: ClubRecord, trip: Trip, settings: ClubSettings) -> dict[tuple[str, str], tuple[str, float]]:
    """What to buy now: {line key: (item, quantity)}."""
    names: dict[tuple[str, str], str] = {}
    totals: dict[tuple[str, str], float] = {}
    for meal in trip.meals:
        for eater in eaters(record, trip, meal):
            for each in dish_for(meal, eater.diet.diet, settings):
                key = line_key(each.item, each.unit)
                names.setdefault(key, each.item)
                totals[key] = totals.get(key, 0) + each.per_person
    lines = {}
    for key, total in totals.items():
        step = settings.shopping_steps[key[1]]
        quantity = tidy(math.ceil(round(total / step, 6)) * step)
        if quantity > 0:
            lines[key] = (names[key], quantity)
    return lines


def shopping_lines(record: ClubRecord, trip: Trip, settings: ClubSettings) -> list[dict]:
    """The shopping list, sorted by item, with what was bought and what is still to top up."""
    wanted = needed(record, trip, settings)
    bought = {line_key(line.item, line.unit): line for line in trip.bought or []}
    lines = []
    for key in sorted(wanted.keys() | bought.keys()):
        item, quantity = wanted.get(key) or (bought[key].item, 0)
        have = bought[key].bought if key in bought else 0
        short = tidy(max(0, quantity - have)) if trip.bought is not None else 0
        lines.append({"item": item, "quantity": quantity, "unit": key[1], "bought": have, "top_up": short})
    return lines


def mark_bought(record: ClubRecord, trip: Trip, settings: ClubSettings) -> None:
    lines = {line_key(line.item, line.unit): line for line in trip.bought or []}
    for key, (item, quantity) in needed(record, trip, settings).items():
        line = lines.setdefault(key, BoughtLine(item, key[1]))
        line.bought = max(line.bought, quantity)
    for line in lines.values():
        line.told = line.bought
    trip.bought = list(lines.values())


def shoppers(trip: Trip) -> list[int]:
    return list(dict.fromkeys(meal.shopper for meal in trip.meals if meal.shopper is not None))


def _contacts(record: ClubRecord, trip: Trip, leaving: int | None = None) -> list[int]:
    """The trip's contacts; failing any, every organiser. Never the person leaving."""
    found = [i for i in trip.contacts if i != leaving and active_organiser(record, i)]
    return found or [i for i in record.members if i != leaving and active_organiser(record, i)]


def _tell(places: TripPlaces, kind: str, trip: Trip, to: list[int], details: dict) -> None:
    for member_id in dict.fromkeys(to):
        places.notices.append(Notice(kind, member_id, trip.id, dict(details)))


# ----- keeping up with whatever changed ----------------------------------------------------------

def keep_meals_up_to_date(places: TripPlaces) -> None:
    """Run after any change: sign-ups, meals and diets all move the food. Repeats do nothing."""
    for trip in places.record.trips.values():
        if trip.cancelled or not trip.meals and trip.bought is None:
            continue
        for meal in trip.meals:
            meal.skips = [member_id for member_id in meal.skips if trip.is_going(member_id)]
            _release_roles_of_leavers(places, trip, meal)
            if places.now < trip.starts_at + ALLERGY_WATCH:
                _warn_of_allergies(places, trip, meal)
        if trip.bought is not None and trip.is_open(places.now):
            _ask_for_top_up(places, trip)


def _release_roles_of_leavers(places: TripPlaces, trip: Trip, meal: Meal) -> None:
    gone: dict[int, list[str]] = {}
    for role in ("cook", "shopper"):
        member_id = getattr(meal, role)
        if member_id is not None and not trip.is_going(member_id):
            gone.setdefault(member_id, []).append(role)
            setattr(meal, role, None)
    for member_id, roles in gone.items():
        _tell(places, tell.MEAL_COOK_GONE, trip, _contacts(places.record, trip, leaving=member_id),
              {"meal_name": meal.name, "role": " and ".join(roles)})


def _warn_of_allergies(places: TripPlaces, trip: Trip, meal: Meal) -> None:
    found = list(allergy_conflicts(places.record, trip, meal, places.settings))
    new = [word for word in found if word not in meal.flagged]
    meal.flagged = found
    if new:
        cook = [meal.cook] if meal.cook is not None else []
        _tell(places, tell.MEAL_ALLERGY, trip, cook + _contacts(places.record, trip),
              {"meal_name": meal.name, "allergen": ", ".join(new)})


def _ask_for_top_up(places: TripPlaces, trip: Trip) -> None:
    wanted = needed(places.record, trip, places.settings)
    lines = {line_key(line.item, line.unit): line for line in trip.bought}
    more = []
    for key, (item, quantity) in sorted(wanted.items()):
        line = lines.get(key)
        if line is None:
            line = lines[key] = BoughtLine(item, key[1])
            trip.bought.append(line)
        if quantity > line.told:
            more.append(f"{item}: {tidy(quantity - line.bought)} {key[1]}")
    for key, line in lines.items():
        quantity = wanted[key][1] if key in wanted else 0
        line.told = max(line.bought, quantity)  # a fall is forgotten, so a later rise is told again
    if more:
        _tell(places, tell.MEAL_TOPUP, trip, shoppers(trip) or _contacts(places.record, trip),
              {"items": "\n".join(more)})

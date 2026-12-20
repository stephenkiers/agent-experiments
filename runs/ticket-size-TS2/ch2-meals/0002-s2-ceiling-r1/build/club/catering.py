"""The club's rules for food on a trip: who eats what, what to buy, and who must be told.

- A meal is for everyone with a place who has not marked themselves out; a guest follows their member.
- A member eats their diet's variant of a meal, else the variant their diet falls back to
  (`diet_fallbacks`), else the main ingredients. Guests eat the main ingredients.
- An allergy is flagged when it matches an ingredient that the person would actually be served.
- Each shopping line is added up over all meals first, then rounded up once.
- A cook or shopper must be going. When they stop, the role is cleared and the contacts are told.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction

from . import notices as tell
from .meals import Ingredient, Meal, Shopped
from .notices import Notice
from .places import TripPlaces
from .records import ClubRecord, Member, Trip
from .settings import ClubSettings

NO_DIET = "none"


@dataclass
class Eater:
    member: Member | None  # None for a guest
    diet: str = NO_DIET
    allergies: list[str] = field(default_factory=list)


def eaters(record: ClubRecord, trip: Trip, meal: Meal) -> list[Eater]:
    found = []
    for booking in trip.going:
        if booking.member_id in meal.skips:
            continue
        member = record.member(booking.member_id)
        if member:
            found.append(Eater(member, member.diet, member.allergies))
        else:
            found.append(Eater(None))
        if booking.guest_name:
            found.append(Eater(None))
    return found


def served(meal: Meal, diet: str, settings: ClubSettings) -> list[Ingredient]:
    """The ingredients someone on this diet eats."""
    tried = set()
    while diet and diet not in tried:
        if diet in meal.variants:
            return meal.variants[diet]
        tried.add(diet)
        diet = settings.diet_fallbacks.get(diet)
    return meal.ingredients


def allergen_key(word: str) -> str:
    """The form allergies are compared in: 'Peanuts' and 'peanut' are the same thing."""
    key = "".join(word.split()).casefold()
    return key[:-1] if len(key) > 3 and key.endswith("s") else key


def allergy_flags(record: ClubRecord, settings: ClubSettings, trip: Trip, meal: Meal) -> dict[str, tuple[str, int]]:
    """Conflicts in this meal: key -> (allergen as the ingredient names it, people affected)."""
    flags: dict[str, tuple[str, int]] = {}
    for eater in eaters(record, trip, meal):
        if not eater.allergies:
            continue
        theirs = {allergen_key(word) for word in eater.allergies}
        present = {}
        for ingredient in served(meal, eater.diet, settings):
            for word in ingredient.allergens:
                present.setdefault(allergen_key(word), word.casefold())
        for key in theirs & present.keys():
            name, people = flags.get(key, (present[key], 0))
            flags[key] = (name, people + 1)
    return flags


# ----- shopping ------------------------------------------------------------------------------

def shopping_lines(record: ClubRecord, settings: ClubSettings, trip: Trip) -> dict[str, dict]:
    """What the trip needs now: one line for each item and unit, keyed and in the order to print."""
    names: dict[str, str] = {}
    totals: dict[str, Fraction] = {}
    units: dict[str, str] = {}
    for meal in trip.meals:
        for eater in eaters(record, trip, meal):
            for ingredient in served(meal, eater.diet, settings):
                key = f"{ingredient.unit}:{''.join(ingredient.item.split()).casefold()}"
                names.setdefault(key, ingredient.item)
                units[key] = ingredient.unit
                totals[key] = totals.get(key, Fraction(0)) + _exact(ingredient.per_person)
    lines = {}
    for key in sorted(totals, key=lambda k: (names[k].casefold(), units[k])):
        if totals[key] > 0:
            step = _exact(settings.shopping_steps[units[key]])
            quantity = _number(math.ceil(totals[key] / step) * step)
            lines[key] = {"item": names[key], "quantity": quantity, "unit": units[key]}
    return lines


def top_up(need: dict[str, dict], shopped: Shopped | None) -> list[dict]:
    """What is still to buy since the shopping was done."""
    if shopped is None:
        return []
    short = []
    for key, line in need.items():
        have = shopped.bought.get(key, {}).get("quantity", 0)
        if line["quantity"] > have:
            short.append({**line, "quantity": _number(_exact(line["quantity"]) - _exact(have))})
    return short


def mark_shopped(trip: Trip, need: dict[str, dict]) -> None:
    shopped = trip.shopped or Shopped()
    for key, line in need.items():
        if line["quantity"] > shopped.bought.get(key, {}).get("quantity", 0):
            shopped.bought[key] = dict(line)
    shopped.told = {key: line["quantity"] for key, line in shopped.bought.items()}
    trip.shopped = shopped


def line_text(line: dict) -> str:
    return f"{line['item']}: {line['quantity']} {line['unit']}"


def _exact(number: float) -> Fraction:
    return Fraction(str(number))


def _number(value: Fraction) -> int | float:
    return value.numerator if value.denominator == 1 else float(value)


# ----- keeping an eye on a trip's meals --------------------------------------------------------

def watch_meals(trip: Trip, places: TripPlaces) -> None:
    """After anything changes: tidy up after leavers and tell people what they need to know.

    Safe to call at any time; repeats do nothing.
    """
    _forget_leavers(trip, places)
    _flag_new_allergies(trip, places)
    _ask_for_top_up(trip, places)


def _forget_leavers(trip: Trip, places: TripPlaces) -> None:
    for meal in trip.meals:
        meal.skips = [member_id for member_id in meal.skips if trip.is_going(member_id)]
        gone: dict[int, list[str]] = {}
        for role in ("cook", "shopper"):
            member_id = getattr(meal, role)
            if member_id is not None and not trip.is_going(member_id):
                gone.setdefault(member_id, []).append(role)
                setattr(meal, role, None)
        if not gone:
            continue
        # One mail for the meal, however many roles (and people) it lost.
        roles = [role for held in gone.values() for role in held]
        places.notices.append(Notice(tell.MEAL_COOK_GONE, None, trip.id,
                                     {"meal_name": meal.name, "role": " and ".join(roles)},
                                     not_to=tuple(gone)))


def _flag_new_allergies(trip: Trip, places: TripPlaces) -> None:
    for meal in trip.meals:
        flags = allergy_flags(places.record, places.settings, trip, meal)
        new = sorted(name for key, (name, _) in flags.items() if key not in meal.alerted)
        meal.alerted = sorted(flags)
        if new:
            cook = (meal.cook,) if meal.cook is not None else ()
            places.notices.append(Notice(tell.MEAL_ALLERGY, None, trip.id,
                                         {"meal_name": meal.name, "allergen": ", ".join(new)}, also_to=cook))


def _ask_for_top_up(trip: Trip, places: TripPlaces) -> None:
    shopped = trip.shopped
    if shopped is None:
        return
    need = shopping_lines(places.record, places.settings, trip)
    increased = any(line["quantity"] > shopped.told.get(key, 0) for key, line in need.items())
    # A fall lowers what is "told" (never below what was bought), so a later rise is mailed again.
    shopped.told = {key: line["quantity"] for key, line in shopped.bought.items()}
    for key, line in need.items():
        shopped.told[key] = max(line["quantity"], shopped.told.get(key, 0))
    if not increased:
        return
    details = {"items": "\n".join(line_text(line) for line in top_up(need, shopped))}
    shoppers = dict.fromkeys(meal.shopper for meal in trip.meals if meal.shopper is not None)
    for member_id in shoppers or [None]:  # no shopper: the trip contacts
        places.notices.append(Notice(tell.MEAL_TOPUP, member_id, trip.id, dict(details)))

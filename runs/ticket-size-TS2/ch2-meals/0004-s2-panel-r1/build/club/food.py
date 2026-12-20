"""The club's rules for food on trips.

- A meal is for every seat on a going booking (members and guests) not marked out of it.
- A member eats their own diet's variant, else the first one found along `diet_fallbacks`, else the
  main ingredients. Guests, and members who never said, eat the main ingredients.
- An allergy never changes anyone's dish: it flags the meal, judged on what each eater really gets.
- Shopping adds each line up across the trip, then rounds it up once to the pack step for its unit.
  What was bought never shrinks; anything more that is needed afterwards is the top-up.
- A cook or shopper must have a place; if they lose it the job is cleared and the contacts are told.
- Food mail stops when a trip is cancelled, or `trip_length_days` after it starts.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import timedelta
from fractions import Fraction

from . import notices as tell
from .meals import Diet, Ingredient, Meal
from .notices import Notice
from .places import TripPlaces
from .records import ClubRecord, Trip
from .settings import ClubSettings

UNKNOWN = "unknown"  # a member who never gave a diet, and any guest

Lines = dict  # (item in lower case, unit) -> [item as first written, exact quantity]


# ----- words for allergens ---------------------------------------------------------------------

def allergen_word(text: str) -> str:
    """One spelling for comparing: 'Peanuts' and 'peanut' are the same word."""
    word = " ".join(text.casefold().replace("-", " ").split())
    if word.endswith("oes"):
        return word[:-2]
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("s") and len(word) > 3 and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def _covered_by(word: str, groups: dict[str, list[str]]) -> set[str]:
    found, waiting = set(), [word]
    while waiting:
        current = waiting.pop()
        if current not in found:
            found.add(current)
            waiting.extend(groups.get(current, []))
    return found


def same_allergen(first: str, second: str, settings: ClubSettings) -> bool:
    """The same word, or one is a group (such as 'nuts') that takes in the other."""
    first, second = allergen_word(first), allergen_word(second)
    groups = settings.allergen_groups
    return second in _covered_by(first, groups) or first in _covered_by(second, groups)


# ----- who eats what ---------------------------------------------------------------------------

@dataclass
class Eater:
    member_id: int
    diet: Diet | None  # None when unknown
    is_guest: bool = False

    @property
    def diet_name(self) -> str:
        return self.diet.diet if self.diet else UNKNOWN


def eaters(record: ClubRecord, trip: Trip, meal: Meal) -> list[Eater]:
    found = []
    for booking in trip.going:
        if booking.member_id in meal.out:
            continue
        found.append(Eater(booking.member_id, record.diets.get(booking.member_id)))
        if booking.guest_name:
            found.append(Eater(booking.member_id, None, is_guest=True))
    return found


def dish_for(meal: Meal, diet: str, settings: ClubSettings) -> list[Ingredient]:
    """The diet's own variant, else the nearest fallback that has one, else the main ingredients."""
    queue, seen = [diet], set()
    while queue:
        current = queue.pop(0)
        if current in meal.variants:
            return meal.variants[current]
        if current not in seen:
            seen.add(current)
            queue.extend(settings.diet_fallbacks.get(current, []))
    return meal.ingredients


def diet_counts(record: ClubRecord, trip: Trip, meal: Meal) -> dict[str, int]:
    counts: dict[str, int] = {}
    for eater in eaters(record, trip, meal):
        counts[eater.diet_name] = counts.get(eater.diet_name, 0) + 1
    return counts


def allergy_flags(record: ClubRecord, settings: ClubSettings, trip: Trip, meal: Meal) -> dict[str, int]:
    """For each allergen in the meal that clashes, how many eaters it clashes for."""
    counts: dict[str, int] = {}
    for eater in eaters(record, trip, meal):
        if eater.diet is None or not eater.diet.allergies:
            continue
        clashes = {allergen_word(allergen)
                   for item in dish_for(meal, eater.diet_name, settings)
                   for allergen in item.allergens
                   if any(same_allergen(allergen, allergy, settings) for allergy in eater.diet.allergies)}
        for allergen in clashes:
            counts[allergen] = counts.get(allergen, 0) + 1
    return counts


# ----- shopping --------------------------------------------------------------------------------

def line_key(item: str, unit: str) -> tuple[str, str]:
    return " ".join(item.casefold().split()), unit


def exact(number: float) -> Fraction:
    return Fraction(str(number))  # so that three lots of 0.1 make 0.3 and no more


def plain(number: Fraction) -> int | float:
    return int(number) if number.denominator == 1 else float(number)


def needed(record: ClubRecord, settings: ClubSettings, trip: Trip) -> Lines:
    """What the trip's meals take, before any rounding."""
    lines: Lines = {}
    for meal in trip.meals:
        for eater in eaters(record, trip, meal):
            for part in dish_for(meal, eater.diet_name, settings):
                line = lines.setdefault(line_key(part.item, part.unit), [part.item, Fraction(0)])
                line[1] += exact(part.per_person)
    return {key: line for key, line in lines.items() if line[1] > 0}


def rounded(lines: Lines, settings: ClubSettings) -> Lines:
    result: Lines = {}
    for key, (item, quantity) in lines.items():
        step = exact(settings.shopping_steps[key[1]])
        result[key] = [item, math.ceil(quantity / step) * step]
    return result


def bought_lines(trip: Trip) -> Lines:
    return read_items(trip.bought or [])


def read_items(items: list[dict]) -> Lines:
    """The opposite of `as_items`."""
    return {line_key(line["item"], line["unit"]): [line["item"], exact(line["quantity"])] for line in items}


def top_up(record: ClubRecord, settings: ClubSettings, trip: Trip) -> Lines:
    """What must still be bought, once the shopping has been marked done."""
    if trip.bought is None:
        return {}
    exactly, bought = needed(record, settings, trip), bought_lines(trip)
    extra: Lines = {}
    for key, (item, quantity) in rounded(exactly, settings).items():
        have = bought.get(key, [item, Fraction(0)])[1]
        if exactly[key][1] > have:
            extra[key] = [item, quantity - have]
    return extra


def as_items(lines: Lines) -> list[dict]:
    ordered = sorted(lines.items(), key=lambda pair: pair[0])
    return [{"item": item, "quantity": plain(quantity), "unit": key[1]} for key, (item, quantity) in ordered]


def mark_bought(record: ClubRecord, settings: ClubSettings, trip: Trip) -> None:
    lines = bought_lines(trip)
    for key, (item, quantity) in rounded(needed(record, settings, trip), settings).items():
        if key not in lines or quantity > lines[key][1]:
            lines[key] = [item, quantity]
    trip.bought = as_items(lines)
    trip.topup_told = []


def undo_bought(trip: Trip) -> None:
    trip.bought = None
    trip.topup_told = []


# ----- jobs ------------------------------------------------------------------------------------

def has_place(record: ClubRecord, trip: Trip, member_id: int) -> bool:
    member = record.member(member_id)
    return member is not None and member.active and trip.is_going(member_id)


def is_shopper(trip: Trip, member_id: int) -> bool:
    return not trip.cancelled and any(meal.shopper == member_id for meal in trip.meals)


# ----- keeping up with changes -----------------------------------------------------------------

def keep_meals_in_step(places: TripPlaces) -> None:
    """Run after anything happens: clear lost jobs and skips, and mail what is newly wrong."""
    for trip in places.record.trips.values():
        if trip.cancelled or not (trip.meals or trip.bought is not None):
            continue
        ends = trip.starts_at + timedelta(days=places.settings.trip_length_days)
        may_mail = places.now < ends
        for meal in trip.meals:
            meal.out = [member_id for member_id in meal.out if trip.is_going(member_id)]
            _clear_lost_jobs(places, trip, meal, may_mail)
            if may_mail:
                _check_allergies(places, trip, meal)
        if may_mail:
            _check_top_up(places, trip)


def _clear_lost_jobs(places: TripPlaces, trip: Trip, meal: Meal, may_mail: bool) -> None:
    gone = {}  # member -> the jobs they held
    for job in ("cook", "shopper"):
        holder = getattr(meal, job)
        if holder is not None and not has_place(places.record, trip, holder):
            gone.setdefault(holder, []).append(job)
            setattr(meal, job, None)
    if gone and may_mail:
        jobs = sorted({job for held in gone.values() for job in held})
        places.notices.append(Notice(tell.MEAL_COOK_GONE, None, trip.id, {
            "meal_name": meal.name, "jobs": " and ".join(jobs),
            "contacts": True, "leave_out": list(gone)}))


def _check_allergies(places: TripPlaces, trip: Trip, meal: Meal) -> None:
    """Mail a clash once; again only if it goes away and comes back. A new cook is told too."""
    current = sorted(allergy_flags(places.record, places.settings, trip, meal))
    new = [allergen for allergen in current if allergen not in meal.alerted]
    cook = [meal.cook] if meal.cook is not None else []
    if new:
        _tell_of_clash(places, trip, meal, new, cook, contacts=True)
    elif current and meal.cook is not None and meal.cook != meal.alerted_cook:
        _tell_of_clash(places, trip, meal, current, cook, contacts=False)
    meal.alerted = current
    meal.alerted_cook = meal.cook if current else None


def _tell_of_clash(places: TripPlaces, trip: Trip, meal: Meal, allergens: list[str],
                   cook: list[int], contacts: bool) -> None:
    places.notices.append(Notice(tell.MEAL_ALLERGY, None, trip.id, {
        "meal_name": meal.name, "allergens": ", ".join(allergens),
        "members": cook, "contacts": contacts}))


def _check_top_up(places: TripPlaces, trip: Trip) -> None:
    """One mail each time the top-up grows; none when it shrinks."""
    extra = top_up(places.record, places.settings, trip)
    told = read_items(trip.topup_told)
    grown = {key: line for key, line in extra.items() if key not in told or line[1] > told[key][1]}
    trip.topup_told = as_items(extra)
    if not grown:
        return
    shoppers = [meal.shopper for meal in trip.meals
                if meal.shopper is not None and _uses(meal, grown)]
    listed = "\n".join(f"- {line['item']}: {line['quantity']} {line['unit']}" for line in as_items(extra))
    places.notices.append(Notice(tell.MEAL_TOPUP, None, trip.id, {
        "items": listed, "members": shoppers, "contacts": not shoppers}))


def _uses(meal: Meal, lines: Lines) -> bool:
    dishes = [meal.ingredients, *meal.variants.values()]
    return any(line_key(part.item, part.unit) in lines for dish in dishes for part in dish)

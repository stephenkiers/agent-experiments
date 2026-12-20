"""The club's rules for food: who eats what, allergy clashes, the shopping list and when to warn.

- A meal is for everyone with a place (guests included), less those who marked themselves out.
- A member eats their diet's variant, else the first variant their diet may fall back to, else the
  main ingredients. A guest eats the main ingredients and has no recorded allergies.
- Only allergies are flagged, never diets, and each eater is checked against what they actually get.
- Each clash is mailed once to the meal's cook and the trip contacts, and again only if it goes
  away and comes back.
- Once shopping is done what was bought never shrinks; a later increase is a top-up.
"""

from __future__ import annotations

import math
from datetime import timedelta
from fractions import Fraction

from . import notices as tell
from .allergens import Allergens
from .larder import Diet, Ingredient, Meal, Shopping
from .membership import active_organiser
from .notices import Notice
from .places import TripPlaces
from .records import Booking, Trip

# Trips record only a start, so for this long after it a trip may still be under way.
DAYS_A_TRIP_MAY_LAST = 7


def food_is_over(trip: Trip, places: TripPlaces) -> bool:
    """Nothing more to warn about or to see: the trip is cancelled or long past."""
    return trip.cancelled or places.now >= trip.starts_at + timedelta(days=DAYS_A_TRIP_MAY_LAST)


def plan_is_locked(trip: Trip, places: TripPlaces) -> bool:
    return places.now >= trip.starts_at - timedelta(hours=places.settings.meal_lock_hours)


def meals_of(trip: Trip, places: TripPlaces) -> list[Meal]:
    return sorted((m for m in places.record.meals.values() if m.trip_id == trip.id), key=lambda m: m.id)


# ----- who eats what ----------------------------------------------------------------------------

def eaters(trip: Trip, meal: Meal) -> list[Booking]:
    return [booking for booking in trip.going if booking.member_id not in meal.skipping]


def headcount(trip: Trip, meal: Meal) -> int:
    return sum(booking.seats for booking in eaters(trip, meal))


def plates(trip: Trip, meal: Meal, places: TripPlaces) -> list[tuple[str, Diet | None]]:
    """One (diet, what the member told us) for each seat eating; guests have told us nothing."""
    found = []
    for booking in eaters(trip, meal):
        told = places.record.diets.get(booking.member_id)
        found.append((told.diet if told else "none", told))
        if booking.guest_name:
            found.append(("none", None))
    return found


def ingredients_for(meal: Meal, diet: str, places: TripPlaces) -> list[Ingredient]:
    for choice in [diet, *places.settings.diet_fallbacks.get(diet, [])]:
        if choice in meal.variants:
            return meal.variants[choice]
    return meal.ingredients


def diet_counts(trip: Trip, meal: Meal, places: TripPlaces) -> dict[str, int]:
    counts: dict[str, int] = {}
    for diet, _ in plates(trip, meal, places):
        counts[diet] = counts.get(diet, 0) + 1
    return counts


def allergy_counts(trip: Trip, meal: Meal, places: TripPlaces) -> dict[str, int]:
    """For each allergen that clashes, how many eaters it would harm."""
    matcher = Allergens(places.settings.allergen_synonyms)
    counts: dict[str, int] = {}
    for diet, told in plates(trip, meal, places):
        if not told or not told.allergies:
            continue
        clashes: set[str] = set()
        for ingredient in ingredients_for(meal, diet, places):
            clashes |= matcher.clashes(told.allergies, ingredient.item, ingredient.allergens)
        for allergen in clashes:
            counts[allergen] = counts.get(allergen, 0) + 1
    return counts


# ----- shopping ---------------------------------------------------------------------------------

def line_key(line: dict) -> str:
    """The same item in the same unit is one line, ignoring case and spaces in the name."""
    return f"{''.join(line['item'].casefold().split())}|{line['unit']}"


def shopping_needed(trip: Trip, places: TripPlaces) -> list[dict]:
    """Every meal's ingredients added up, then each line rounded up once to its unit's pack size."""
    if trip.cancelled:
        return []
    totals: dict[str, dict] = {}
    for meal in meals_of(trip, places):
        for diet, _ in plates(trip, meal, places):
            for ingredient in ingredients_for(meal, diet, places):
                line = {"item": ingredient.item, "unit": ingredient.unit}
                total = totals.setdefault(line_key(line), {**line, "quantity": Fraction(0)})
                total["quantity"] += _exact(ingredient.per_person)
    lines = []
    for total in totals.values():
        step = _exact(places.settings.shopping_steps[total["unit"]])
        quantity = math.ceil(total["quantity"] / step) * step
        if quantity > 0:
            lines.append({"item": total["item"], "quantity": _plain(quantity), "unit": total["unit"]})
    return lines


def top_up(needed: list[dict], shopping: Shopping) -> list[dict]:
    bought = {line_key(line): _exact(line["quantity"]) for line in shopping.bought}
    short = []
    for line in needed:
        missing = _exact(line["quantity"]) - bought.get(line_key(line), 0)
        if missing > 0:
            short.append({**line, "quantity": _plain(missing)})
    return short


def mark_bought(trip: Trip, places: TripPlaces) -> None:
    """Record that everything now needed has been bought, keeping anything bought before."""
    shopping = places.record.shopping.setdefault(trip.id, Shopping())
    bought = {line_key(line): dict(line) for line in shopping.bought}
    for line in shopping_needed(trip, places):
        had = bought.get(line_key(line))
        if had is None or _exact(line["quantity"]) > _exact(had["quantity"]):
            bought[line_key(line)] = line
    shopping.bought = list(bought.values())
    shopping.top_up_announced = {}
    shopping.top_up_told = []


def _exact(number: float) -> Fraction:
    return Fraction(str(number))


def _plain(number: Fraction) -> float:
    return int(number) if number.denominator == 1 else float(number)


# ----- keeping up with changes ------------------------------------------------------------------

def tend_food(places: TripPlaces) -> None:
    """Bring food in line with who is going now, and say what has newly become worth saying."""
    with_food = {meal.trip_id for meal in places.record.meals.values()} | set(places.record.shopping)
    for trip_id in sorted(with_food):
        trip = places.record.trips.get(trip_id)
        if trip is None:
            continue
        meals = meals_of(trip, places)
        for meal in meals:
            _forget_those_no_longer_going(trip, meal)
        if food_is_over(trip, places):
            continue
        for meal in meals:
            _warn_of_clashes(trip, meal, places)
        _ask_for_top_up(trip, places)


def _forget_those_no_longer_going(trip: Trip, meal: Meal) -> None:
    meal.skipping = [member_id for member_id in meal.skipping if trip.is_going(member_id)]
    if meal.cook is not None and not trip.is_going(meal.cook):
        meal.cook = None
    if meal.shopper is not None and not trip.is_going(meal.shopper):
        meal.shopper = None


def trip_contacts(trip: Trip, places: TripPlaces) -> list[int]:
    """The trip's contacts; every organiser if it has none left."""
    record = places.record
    contacts = [i for i in trip.contacts if active_organiser(record, i)]
    return contacts or [i for i in record.members if active_organiser(record, i)]


def _warn_of_clashes(trip: Trip, meal: Meal, places: TripPlaces) -> None:
    clashes = allergy_counts(trip, meal, places)
    meal.warned = {allergen: told for allergen, told in meal.warned.items() if allergen in clashes}
    cook = [meal.cook] if meal.cook is not None else []
    for allergen in sorted(clashes):
        told = meal.warned.setdefault(allergen, [])
        for member_id in dict.fromkeys(cook + trip_contacts(trip, places)):
            if member_id not in told:
                told.append(member_id)
                places.notices.append(Notice(tell.MEAL_ALLERGY, member_id, trip.id,
                                             {"meal_name": meal.name, "allergen": allergen}))


def _ask_for_top_up(trip: Trip, places: TripPlaces) -> None:
    shopping = places.record.shopping.get(trip.id)
    if shopping is None:
        return
    short = top_up(shopping_needed(trip, places), shopping)
    extra = {line_key(line): line["quantity"] for line in short}
    if any(quantity > shopping.top_up_announced.get(key, 0) for key, quantity in extra.items()):
        shopping.top_up_told = []
    shopping.top_up_announced = extra
    if not short:
        shopping.top_up_told = []
        return
    shoppers = [meal.shopper for meal in meals_of(trip, places) if meal.shopper is not None]
    items = "\n".join(f"- {line['item']}: {line['quantity']} {line['unit']}" for line in short)
    for member_id in dict.fromkeys(shoppers or trip_contacts(trip, places)):
        if member_id not in shopping.top_up_told:
            shopping.top_up_told.append(member_id)
            places.notices.append(Notice(tell.MEAL_TOPUP, member_id, trip.id, {"items": items}))

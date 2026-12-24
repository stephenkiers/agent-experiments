"""Meal work that falls due on its own: keeping the plan true as people come and go, and telling
the right people once. Each pass compares the plan with the trip as it stands now,
so it can be run as often as you like and says each thing once.
"""

from __future__ import annotations

from . import meal_rules as rules
from . import meal_words as words
from .records import Diet, TripMeals
from .meal_settings import NO_DIET
from .notices import Notice
from .trip_views import TripPlaces
from .records import Trip


def validate_meals(trip: Trip, places: TripPlaces) -> None:
    plan = places.record.meal_plans.get(trip.id)
    if plan is None or not plan.meals:
        return
    settings = places.settings.meals
    going = {booking.member_id for booking in trip.going}
    for meal in plan.meals:
        meal.skipped = [member_id for member_id in meal.skipped if member_id in going]
        gone = []
        for role in ("cook", "shopper"):
            holder = getattr(meal, role)
            if holder is not None and holder not in going:
                setattr(meal, role, None)
                gone.append(role)
        if gone:  # one mail per meal, even when one person held both roles
            _tell_contacts(places, trip, words.COOK_GONE, {"meal_name": meal.name, "role": " and ".join(gone)})
    _watch_allergies(trip, plan, places, settings)
    _watch_shopping(trip, plan, places, settings)
    if getattr(settings, "warn_unfed", False):
        _watch_skips(trip, plan, places)


def _watch_skips(trip: Trip, plan: TripMeals, places: TripPlaces) -> None:
    """A meal nobody is eating any more is flagged to the cook and the contacts, once."""
    for meal in plan.meals:
        eating = []
        for booking in trip.going:
            if booking.member_id in meal.skipped:
                continue
            own = places.record.diets.get(booking.member_id) or Diet()
            eating.append(rules.Eater(booking.member_id, own.diet, tuple(own.allergies)))
            if booking.guest_name:
                eating.append(rules.guest_eater(booking))
        key = f"{meal.id}:unfed"
        if eating:
            if key in plan.allergies_flagged:
                plan.allergies_flagged.remove(key)
            continue
        if key in plan.allergies_flagged:
            continue
        plan.allergies_flagged.append(key)
        details = {"meal_name": meal.name, "role": "eaters"}
        _tell(places, trip, [meal.cook] if meal.cook is not None else [], words.COOK_GONE, details)
        _tell_contacts(places, trip, words.COOK_GONE, details)


def _tell_contacts(places: TripPlaces, trip: Trip, kind: str, details: dict) -> None:
    """To the trip's contacts; the post sends it to those still organisers, or else the club contact."""
    places.notices.append(Notice(kind, None, trip.id, dict(details), to_contacts=True))


def _tell(places: TripPlaces, trip: Trip, member_ids: list[int], kind: str, details: dict) -> None:
    for member_id in dict.fromkeys(member_ids):
        member = places.record.member(member_id)
        if member is not None and member.active:
            places.notices.append(Notice(kind, member_id, trip.id, dict(details)))


def _watch_allergies(trip: Trip, plan: TripMeals, places: TripPlaces, settings) -> None:
    now_flagged = []
    for meal in plan.meals:
        hit: dict[str, set] = {}
        for person in rules.eaters(places.record, trip, meal):
            if not person.allergies:
                continue
            seen = set()
            current = person.diet
            eaten = meal.ingredients
            while current and current not in seen:
                seen.add(current)
                if current in meal.variants:
                    eaten = meal.variants[current]
                    break
                current = settings.diet_fallbacks.get(current)
            for ingredient in eaten:
                for allergen in ingredient.allergens:
                    if allergen.strip().lower() in person.allergies:
                        hit.setdefault(allergen.strip().lower(), set()).add((person.member_id, person.is_guest))
        flags = [{"allergen": allergen, "people": len(ids)} for allergen, ids in sorted(hit.items())]
        for flag in flags:
            key = f"{meal.id}:{flag['allergen']}"
            now_flagged.append(key)
            if key not in plan.allergies_flagged:
                details = {"meal_name": meal.name, "allergen": flag["allergen"]}
                _tell(places, trip, [meal.cook] if meal.cook is not None else [], words.ALLERGY, details)
                _tell_contacts(places, trip, words.ALLERGY, details)
    plan.allergies_flagged = now_flagged


def _watch_shopping(trip: Trip, plan: TripMeals, places: TripPlaces, settings) -> None:
    shopped = plan.shopped
    if shopped is None:
        return
    needs = rules.shopping_needs(places.record, trip, plan, settings)
    short = rules.top_up(needs, shopped.bought)
    raised = [key for key, line in short.items() if line["quantity"] > shopped.flagged.get(key, 0)]
    shopped.flagged = {key: line["quantity"] for key, line in short.items()}
    if not raised:
        return
    shoppers = [meal.shopper for meal in plan.meals if meal.shopper is not None]
    items = "\n".join(f"{short[key]['item']}: {short[key]['quantity']} {short[key]['unit']}" for key in sorted(short))
    if shoppers:
        _tell(places, trip, shoppers, words.TOP_UP, {"items": items})
    else:
        _tell_contacts(places, trip, words.TOP_UP, {"items": items})

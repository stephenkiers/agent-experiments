"""Meal work that falls due on its own: keeping the plan true as people come and go, and telling
the right people once. Each pass compares the plan with the trip as it stands now,
so it can be run as often as you like and says each thing once.
"""

from __future__ import annotations

from datetime import date

from . import meal_rules as rules
from . import meal_words as words
from .meal_records import TripMeals
from .notices import Notice
from .places import TripPlaces
from .records import Trip


def watch_meals(trip: Trip, places: TripPlaces) -> None:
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
            _tell(places, trip, _contacts(trip), words.COOK_GONE, {"meal_name": meal.name, "role": " and ".join(gone)})
    _watch_allergies(trip, plan, places, settings)
    _watch_shopping(trip, plan, places, settings)


def brief_the_cook(trip: Trip, plan: TripMeals, meal, places: TripPlaces) -> None:
    """Tell a meal's cook how many eat, how many of each diet, and which allergies to avoid."""
    if meal.cook is None:
        return
    eating = rules.eaters(places.record, trip, meal)
    counts = rules.diet_counts(eating)
    allergies = sorted({allergy for person in eating for allergy in person.allergies})
    _tell(places, trip, [meal.cook], words.COOK_BRIEF, {
        "meal_name": meal.name, "eating": len(eating),
        "diets": "\n".join(f"{diet}: {counts[diet]}" for diet in sorted(counts)),
        "allergies": ", ".join(allergies) if allergies else "none"})


def tell_meal_moved(trip: Trip, meal, places: TripPlaces, old_skipped: list[int]) -> None:
    """Tell everyone going that a meal has a new date; those who had skipped it are asked again."""
    day = date.fromisoformat(meal.date)
    new_date = f"{day:%A} {day.day} {day:%B %Y}"
    for member_id in dict.fromkeys(booking.member_id for booking in trip.going):
        again = "\nPlease tell us again if you will not eat it.\n" if member_id in old_skipped else ""
        _tell(places, trip, [member_id], words.MOVED,
              {"meal_name": meal.name, "new_date": new_date, "again": again})


def _contacts(trip: Trip) -> list[int]:
    return list(trip.contacts)


def _tell(places: TripPlaces, trip: Trip, member_ids: list[int], kind: str, details: dict) -> None:
    for member_id in dict.fromkeys(member_ids):
        member = places.record.member(member_id)
        if member is not None and member.active:
            places.notices.append(Notice(kind, member_id, trip.id, dict(details)))


def _watch_allergies(trip: Trip, plan: TripMeals, places: TripPlaces, settings) -> None:
    now_flagged = []
    for meal in plan.meals:
        flags = rules.allergy_flags(rules.eaters(places.record, trip, meal), meal, settings)
        for flag in flags:
            key = f"{meal.id}:{flag['allergen']}"
            now_flagged.append(key)
            if key not in plan.allergies_flagged:
                _tell(places, trip, ([meal.cook] if meal.cook is not None else []) + _contacts(trip),
                      words.ALLERGY, {"meal_name": meal.name, "allergen": flag["allergen"]})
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
    _tell(places, trip, shoppers or _contacts(trip), words.TOP_UP, {"items": items})

"""How food looks to whoever asks.

- Any member reads the meal plan and headcounts.
- Diet counts and allergy flags are for organisers and that meal's cook, as numbers only.
- Who has which diet and allergy is for organisers alone. Notes are never shown.
"""

from __future__ import annotations

from .kitchen import allergy_counts, diet_counts, food_is_over, headcount
from .larder import Meal
from .places import TripPlaces
from .records import Member, Trip


def meal_view(trip: Trip, meal: Meal, viewer: Member, places: TripPlaces) -> dict:
    data = meal.to_dict()
    view = {key: data[key] for key in ("id", "name", "kind", "ingredients", "variants", "cook", "shopper")}
    view["headcount"] = headcount(trip, meal)
    if trip.is_going(viewer.id):
        view["eating"] = viewer.id not in meal.skipping
    if viewer.organiser or meal.cook == viewer.id:
        view["diets"] = diet_counts(trip, meal, places)
        view["allergy_flags"] = allergy_flags(trip, meal, places)
    return view


def allergy_flags(trip: Trip, meal: Meal, places: TripPlaces) -> list[dict]:
    return [{"allergen": allergen, "count": count}
            for allergen, count in sorted(allergy_counts(trip, meal, places).items())]


def people(trip: Trip, places: TripPlaces) -> list[dict]:
    """Who is going and what they told us; `diet` is null for someone who has not said."""
    if food_is_over(trip, places):
        return []
    lines = []
    for booking in trip.going:
        member = places.record.member(booking.member_id)
        if member is None or not member.active:
            continue
        told = places.record.diets.get(member.id)
        lines.append({"member_id": member.id, "name": member.name, "guest_name": booking.guest_name,
                      "diet": told.diet if told else None, "allergies": list(told.allergies) if told else []})
    return lines

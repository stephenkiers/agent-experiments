"""How the meals look to whoever asks.

- Anyone logged in sees the menu, the ingredients with their allergen labels, and whether they eat.
- A meal's cook also sees variants, diet counts and allergy counts, never names.
- Organisers also see who has what, by name. Notes are never shown.
"""

from __future__ import annotations

from . import catering
from .food_records import Meal
from .places import TripPlaces
from .records import Member, Trip


def menu(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    view = {"meals": [_meal(trip, meal, viewer, places) for meal in trip.meals]}
    if viewer.organiser:
        view["people"] = [_person(eater) for eater in catering.seats(places.record, trip)]
    return view


def _meal(trip: Trip, meal: Meal, viewer: Member, places: TripPlaces) -> dict:
    record, settings = places.record, places.settings
    at_table = catering.eaters(record, trip, meal)
    cook = record.member(meal.cook) if meal.cook else None
    view = {"id": meal.id, "name": meal.name, "kind": meal.kind, "ingredients": meal.ingredients,
            "headcount": len(at_table), "cook": meal.cook,
            "eating": trip.is_going(viewer.id) and viewer.id not in meal.skipping}
    if cook and (viewer.organiser or trip.is_going(viewer.id)):
        view["cook_name"] = cook.short_name
    if viewer.organiser or (viewer.id == meal.cook and not trip.cancelled):
        view["variants"] = meal.variants
        view["diet_counts"] = catering.diet_counts(at_table)
        view["allergy_flags"] = catering.allergy_flags(meal, at_table, settings)
    if viewer.organiser:
        view["shopper"] = meal.shopper
        view["people"] = [_person(eater) for eater in at_table]
    return view


def _person(eater: catering.Eater) -> dict:
    return {"member_id": eater.member_id, "name": eater.name, "guest": eater.guest,
            "diet": eater.needs.diet, "allergies": eater.needs.allergies, "recorded": eater.recorded}

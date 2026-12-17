"""How a meal looks to whoever asks. Diets are medical details, so:

- everyone sees the meal, the headcount and whether they themselves are eating it;
- its cook and organisers also see how many follow each diet, and allergy counts;
- only organisers see who has what. Notes are never shown.
"""

from __future__ import annotations

from collections import Counter

from .meals import allergy_conflicts, eaters
from .places import TripPlaces
from .records import Meal, Member, Trip


def meal_view(trip: Trip, meal: Meal, viewer: Member, places: TripPlaces) -> dict:
    record = places.record
    eating = eaters(record, trip, meal)
    stored = meal.to_dict()
    view = {key: stored[key] for key in ("id", "name", "kind", "ingredients", "variants", "cook", "shopper")}
    view["headcount"] = len(eating)
    view["eating"] = any(eater.member_id == viewer.id for eater in eating)
    if viewer.organiser or meal.cook == viewer.id:
        view["diets"] = dict(Counter(eater.diet.diet for eater in eating))
        view["allergy_flags"] = [{"allergen": word, "people": count} for word, count
                                 in allergy_conflicts(record, trip, meal, places.settings).items()]
    if viewer.organiser:
        view["people"] = [{"member_id": eater.member_id, "name": record.member(eater.member_id).name,
                           "diet": eater.diet.diet, "allergies": list(eater.diet.allergies)}
                          for eater in eating if eater.member_id is not None]
    return view

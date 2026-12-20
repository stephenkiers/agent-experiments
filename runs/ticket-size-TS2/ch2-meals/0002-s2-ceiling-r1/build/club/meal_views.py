"""How meals and shopping look to whoever asks. Diets are private.

- Everyone sees the meal, its cook and shopper, the head count, the ingredients and whether
  they themselves are eating.
- The meal's cook and organisers also see the variants, how many follow each diet and how many
  are affected by each allergy.
- Only organisers see who has what. Nobody sees another member's notes.
"""

from __future__ import annotations

from collections import Counter

from .catering import allergy_flags, eaters, shopping_lines, top_up
from .meals import Meal
from .places import TripPlaces
from .records import Member, Trip


def meal_view(trip: Trip, meal: Meal, viewer: Member, places: TripPlaces) -> dict:
    record, settings = places.record, places.settings
    eating = eaters(record, trip, meal)
    data = meal.to_dict()
    view = {key: data[key] for key in ("id", "name", "kind", "ingredients", "cook", "shopper")}
    view["headcount"] = len(eating)
    view["eating"] = trip.is_going(viewer.id) and viewer.id not in meal.skips
    if not (viewer.organiser or viewer.id == meal.cook):
        return view
    view["variants"] = data["variants"]
    view["diets"] = dict(Counter(eater.diet for eater in eating))
    flags = allergy_flags(record, settings, trip, meal)
    view["allergy_flags"] = [{"allergen": name, "people": people} for name, people in sorted(flags.values())]
    if viewer.organiser:
        view["people"] = [{"member_id": eater.member.id, "name": eater.member.name,
                           "diet": eater.diet, "allergies": list(eater.allergies)}
                          for eater in eating if eater.member]
    return view


def shopping_view(trip: Trip, places: TripPlaces) -> dict:
    need = shopping_lines(places.record, places.settings, trip)
    bought = trip.shopped.bought.values() if trip.shopped else []
    return {
        "items": list(need.values()),
        "shopped": trip.shopped is not None,
        "bought": sorted((dict(line) for line in bought), key=lambda l: (l["item"].casefold(), l["unit"])),
        "top_up": top_up(need, trip.shopped),
    }

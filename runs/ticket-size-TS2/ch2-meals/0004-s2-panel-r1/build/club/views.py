"""How a trip looks to whoever asks.

- Everyone sees the trip and their own place (`me`).
- A member with a place also sees who else is going, as "Mary O.".
- Organisers see everyone going and waiting, with phone numbers and guests.

For meals:
- Everyone logged in sees the meals, how many they are for, and who is cook and shopper (by number).
- The cook and organisers also see counts by diet and by allergy clash, never names.
- Only organisers see who has which diet and allergies.
"""

from __future__ import annotations

from . import food
from .clock import club_time_text, write_time
from .meals import Meal
from .places import TripPlaces
from .records import Booking, ClubRecord, Member, Trip


def trip_summary(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    return {
        "id": trip.id,
        "title": trip.title,
        "starts_at": write_time(trip.starts_at),
        "places": trip.places,
        "places_taken": trip.places_taken(),
        "cancelled": trip.cancelled,
        "contacts": list(trip.contacts),
        "me": places.standing(trip, viewer.id),
    }


def trip_in_full(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    view = trip_summary(trip, viewer, places)
    record = places.record
    if viewer.organiser:
        view["going"] = [_organiser_line(record, booking) for booking in trip.going]
        view["waiting"] = [_organiser_line(record, booking) for booking in trip.waiting]
        return view
    elif trip.is_going(viewer.id):
        view["going"] = [{"name": _member(record, booking).short_name} for booking in trip.going]
    return view


def _organiser_line(record: ClubRecord, booking: Booking) -> dict:
    member = _member(record, booking)
    return {"member_id": member.id, "name": member.name, "phone": member.phone,
            "guest_name": booking.guest_name}


def _member(record: ClubRecord, booking: Booking) -> Member:
    return record.member(booking.member_id) or Member(booking.member_id, "", "Former member", "", False, False)


def meal_view(trip: Trip, meal: Meal, viewer: Member, places: TripPlaces) -> dict:
    record, settings = places.record, places.settings
    eaters = food.eaters(record, trip, meal)
    stored = meal.to_dict()
    view = {key: stored[key] for key in ("id", "name", "kind", "ingredients", "variants", "cook", "shopper")}
    view["headcount"] = len(eaters)
    if trip.is_going(viewer.id):
        view["eating"] = viewer.id not in meal.out
    if viewer.organiser or (meal.cook == viewer.id and not trip.cancelled):
        view["diet_counts"] = food.diet_counts(record, trip, meal)
        view["allergy_flags"] = food.allergy_flags(record, settings, trip, meal)
    if viewer.organiser:
        view["people"] = [
            {"member_id": eater.member_id, "name": record.members[eater.member_id].name,
             "diet": eater.diet_name, "allergies": list(eater.diet.allergies) if eater.diet else []}
            for eater in eaters if not eater.is_guest and eater.member_id in record.members]
    return view


def shopping_view(trip: Trip, places: TripPlaces) -> dict:
    """`items` is what the meals need now; `bought` and `top_up` follow once shopping is done."""
    record, settings = places.record, places.settings
    view = {"items": food.as_items(food.rounded(food.needed(record, settings, trip), settings))}
    if trip.bought is not None:
        view["bought"] = list(trip.bought)
        view["top_up"] = food.as_items(food.top_up(record, settings, trip))
    return view


def printable_sheet(trip: Trip, places: TripPlaces) -> dict:
    """The shopping list as plain text to print: no names and no diets."""
    view = shopping_view(trip, places)
    lines = [f"Shopping for {trip.title}", club_time_text(trip.starts_at, places.settings.zone)]
    sections = [("To buy", "items")]
    if "bought" in view:
        sections = [("Already bought", "bought"), ("Still to buy", "top_up")]
    for heading, key in sections:
        lines += ["", heading]
        lines += [f"[ ] {line['item']}: {line['quantity']} {line['unit']}" for line in view[key]] or ["Nothing."]
    return {**view, "text": "\n".join(lines) + "\n"}

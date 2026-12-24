"""How a trip looks to whoever asks.

- Everyone sees the trip and their own place (`me`).
- A member with a place also sees who else is going, as "Mary O.".
- Organisers see everyone going and waiting, with phone numbers and guests.
"""

from __future__ import annotations

from .clock import write_time
from .places import TripPlaces
from .records import Booking, ClubRecord, Member, Trip
from .timed_work import reminder_at


def trip_summary(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    return {
        "id": trip.id,
        "title": trip.title,
        "starts_at": write_time(trip.starts_at),
        "places": trip.places,
        "places_taken": trip.places_taken(),
        "cancelled": trip.cancelled,
        "contacts": list(trip.contacts),
        "meeting_point": trip.meeting_point,
        "reserve_limit": trip.reserve_limit,
        "me": places.standing(trip, viewer.id),
        "signup_closes_at": _closes_at(trip, viewer, places),
    }


def trip_in_full(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    view = trip_summary(trip, viewer, places)
    record = places.record
    if viewer.organiser:
        view["going"] = [_organiser_line(record, booking, write_time(reminder_at(trip, places, booking.member_id)))
                         for booking in trip.going]
        view["waiting"] = [_organiser_line(record, booking) for booking in trip.waiting]
        return view
    elif trip.is_going(viewer.id):
        view["going"] = [{"name": _member(record, booking).short_name} for booking in trip.going]
    return view


def _organiser_line(record: ClubRecord, booking: Booking, reminder_at: str | None = None) -> dict:
    member = _member(record, booking)
    line = {"member_id": member.id, "name": member.name, "phone": member.phone,
            "guest_name": booking.guest_name,
            "guest_diet": booking.guest_diet if booking.guest_name else "none",
            "guest_allergies": list(booking.guest_allergies) if booking.guest_name else []}
    if reminder_at is not None:
        line["reminder_at"] = reminder_at
    return line


def _member(record: ClubRecord, booking: Booking) -> Member:
    return record.member(booking.member_id) or Member(booking.member_id, "", "Former member", "", False, False)


def _closes_at(trip: Trip, viewer: Member, places: TripPlaces) -> str | None:
    closes = places.signup_closes_at(trip, viewer)
    return None if closes is None else write_time(closes)

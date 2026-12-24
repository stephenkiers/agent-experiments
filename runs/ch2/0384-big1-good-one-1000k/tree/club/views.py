"""How a trip looks to whoever asks.

- Everyone sees the trip and their own place (`me`).
- A member with a place also sees who else is going, as "Mary O.".
- Organisers see everyone going and waiting, with phone numbers and guests.
"""

from __future__ import annotations

from .clock import write_time
from .places import TripPlaces
from .timed_work import reminder_time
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
        "meeting_point": trip.meeting_point,
        "reserve_limit": trip.reserve_limit,
        "signup_closes_at": _closing(places.signup_closes_at(trip, viewer)),
        "me": places.standing(trip, viewer.id),
    }


def _closing(moment) -> str | None:
    return write_time(moment) if moment is not None else None


def trip_in_full(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    view = trip_summary(trip, viewer, places)
    record = places.record
    if viewer.organiser:
        view["going"] = [_organiser_line(record, booking, trip, places) for booking in trip.going]
        view["waiting"] = [_organiser_line(record, booking) for booking in trip.waiting]
        return view
    elif trip.is_going(viewer.id):
        view["going"] = [{"name": _member(record, booking).short_name} for booking in trip.going]
    return view


def _organiser_line(record: ClubRecord, booking: Booking, trip: Trip | None = None,
                    places: TripPlaces | None = None) -> dict:
    member = _member(record, booking)
    line = {"member_id": member.id, "name": member.name, "phone": member.phone,
            "guest_name": booking.guest_name, "guest_diet": booking.guest_diet if booking.guest_name else "none",
            "guest_allergies": list(booking.guest_allergies) if booking.guest_name else []}
    if trip is not None and places is not None and trip.is_going(member.id):
        line["reminder_at"] = write_time(reminder_time(trip, places, member))
    return line


def _member(record: ClubRecord, booking: Booking) -> Member:
    return record.member(booking.member_id) or Member(booking.member_id, "", "Former member", "", False, False)

"""How a trip looks to whoever asks.

- Everyone sees the trip and their own place (`me`).
- A member with a place also sees who else is going, as "Mary O.".
- Organisers see everyone going and waiting, with phone numbers and guests.
"""

from __future__ import annotations

from .clock import local_date, write_time
from .cabins import room_and_mates
from .places import TripPlaces
from .records import Booking, ClubRecord, Member, Trip
from .timed_work import reminder_time
from .zones import member_zone


def trip_summary(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    closes = places.signups_close_at(trip, viewer)
    return {
        "id": trip.id,
        "title": trip.title,
        "starts_at": write_time(trip.starts_at),
        "places": trip.places,
        "meeting_point": trip.meeting_point,
        "places_taken": trip.places_taken(),
        "reserve_limit": trip.reserve_limit,
        "cancelled": trip.cancelled,
        "contacts": list(trip.contacts),
        "me": places.standing(trip, viewer.id),
        "signup_closes_at": None if closes is None else write_time(closes),
    }


def my_trip(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    """One of the viewer's own bookings, for their list of trips."""
    entry = {
        "id": trip.id,
        "title": trip.title,
        "starts_at": write_time(trip.starts_at),
        "meeting_point": trip.meeting_point,
        "status": places.standing(trip, viewer.id)["status"],
        "date": local_date(trip.starts_at, member_zone(viewer, places.settings)),
        "room": room_and_mates(places.record, trip, viewer)[0],
    }
    position = trip.waiting_position(viewer.id)  # an offer does not take them off the list
    if position is not None:
        entry["position"] = position
    return entry


def trip_in_full(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    view = trip_summary(trip, viewer, places)
    record = places.record
    if viewer.organiser:
        view["going"] = [{**_organiser_line(record, booking),
                          "reminder_at": _reminder_at(trip, booking.member_id, places)}
                         for booking in trip.going]
        view["waiting"] = [_organiser_line(record, booking) for booking in trip.waiting]
        return view
    elif trip.is_going(viewer.id):
        view["going"] = [{"name": _member(record, booking).short_name} for booking in trip.going]
    return view


def _organiser_line(record: ClubRecord, booking: Booking) -> dict:
    member = _member(record, booking)
    return {"member_id": member.id, "name": member.name, "phone": member.phone,
            "guest_name": booking.guest_name,
            "guest_diet": booking.guest_diet, "guest_allergies": list(booking.guest_allergies)}


def _reminder_at(trip: Trip, member_id: int, places: TripPlaces) -> str | None:
    """When this person's reminder is due, or was due if it has been sent."""
    due = trip.reminder_due.get(member_id)
    if due is None:
        zone = member_zone(places.record.member(member_id), places.settings)
        try:
            due = reminder_time(trip, places.settings, zone)
        except OverflowError:  # a start at the very edge of the calendar has no earlier day
            return None
    return write_time(due)


def _member(record: ClubRecord, booking: Booking) -> Member:
    return record.member(booking.member_id) or Member(booking.member_id, "", "Former member", "", False, False)

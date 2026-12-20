"""How a trip looks to whoever asks.

- Everyone sees the trip and their own place (`me`).
- A member with a place also sees who else is going, as "Mary O.".
- Organisers see everyone going and waiting, with phone numbers and guests.
- Rooms: a member sees only their own room and who shares it; organisers see the whole plan.
"""

from __future__ import annotations

from .cabins import mates_of
from .clock import write_time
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


def cabins_for_organiser(trip: Trip, record: ClubRecord) -> dict:
    def people(room: str | None) -> list[dict]:
        lines = []
        for booking in trip.going:
            if trip.beds.get(booking.member_id) != room:
                continue
            member = _member(record, booking)
            lines.append({"member_id": member.id, "name": member.name})
            if booking.guest_name:
                lines.append({"member_id": member.id, "name": booking.guest_name, "guest": True})
        return lines

    return {
        "rooms": [{**room.to_dict(), "occupants": people(room.name)} for room in trip.rooms],
        "unplaced": people(None),
        "together": [list(group) for group in trip.together],
        "placed_by_hand": sorted(trip.pins),
        "need_accessible": sorted(trip.step_free),
    }


def cabins_for_member(trip: Trip, viewer: Member, record: ClubRecord) -> dict:
    room = None if trip.cancelled or not trip.is_going(viewer.id) else trip.beds.get(viewer.id)
    mates = mates_of(record, trip, viewer.id) if room else []
    return {"room": room, "mates": [{"name": name} for name in mates]}


def _organiser_line(record: ClubRecord, booking: Booking) -> dict:
    member = _member(record, booking)
    return {"member_id": member.id, "name": member.name, "phone": member.phone,
            "guest_name": booking.guest_name}


def _member(record: ClubRecord, booking: Booking) -> Member:
    return record.member(booking.member_id) or Member(booking.member_id, "", "Former member", "", False, False)

"""How a trip looks to whoever asks.

- Everyone sees the trip and their own place (`me`).
- A member with a place also sees who else is going, as "Mary O.".
- Organisers see everyone going and waiting, with phone numbers and guests.
- Of the rooms, organisers see the whole plan; a member sees only their own room and who is in it.
"""

from __future__ import annotations

from .cabins import roommates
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


def _organiser_line(record: ClubRecord, booking: Booking) -> dict:
    member = _member(record, booking)
    return {"member_id": member.id, "name": member.name, "phone": member.phone,
            "guest_name": booking.guest_name}


def _member(record: ClubRecord, booking: Booking) -> Member:
    return record.member(booking.member_id) or Member(booking.member_id, "", "Former member", "", False, False)


def room_plan(trip: Trip, places: TripPlaces) -> dict:
    """For organisers. A guest has no member number, so is shown on their host's line."""
    cabins, record = trip.cabins, places.record

    def line(booking: Booking) -> dict:
        member = _member(record, booking)
        return {"member_id": member.id, "name": member.name, "guest_name": booking.guest_name,
                "pinned": booking.member_id in cabins.pinned}

    rooms = []
    for room in cabins.rooms:
        inside = [b for b in trip.going if cabins.assigned.get(b.member_id) == room.name]
        rooms.append({"name": room.name, "beds": room.beds, "beds_taken": sum(b.seats for b in inside),
                      "occupants": [line(booking) for booking in inside]})
    left_out = [line(b) for b in trip.going if b.member_id not in cabins.assigned] if cabins.rooms else []
    return {"rooms": rooms, "without_a_bed": left_out}


def own_room(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    record = places.record
    wished = [record.member(member_id) for member_id in trip.cabins.wishes.get(viewer.id, [])]
    return {"room": trip.cabins.assigned.get(viewer.id),
            "mates": [{"name": name} for _, name in roommates(trip, places, viewer.id)],
            "with": [friend.email for friend in wished if friend and friend.active]}

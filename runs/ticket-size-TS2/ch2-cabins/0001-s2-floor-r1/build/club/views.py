"""How a trip looks to whoever asks.

- Everyone sees the trip and their own place (`me`).
- A member with a place also sees who else is going, as "Mary O.".
- Organisers see everyone going and waiting, with phone numbers and guests.
- Rooms: organisers see the whole plan; a member sees their own room and who shares it.
"""

from __future__ import annotations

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


def cabins_view(trip: Trip, viewer: Member, record: ClubRecord) -> dict:
    """The room plan. A cancelled trip has nobody in its rooms."""
    bookings = [] if trip.cancelled else trip.going
    berths = {booking.member_id: trip.berths.get(booking.member_id) for booking in bookings}
    if viewer.organiser:
        return {
            "rooms": [{"name": room.name, "beds": room.beds,
                       "occupants": [_occupant(trip, record, booking) for booking in bookings
                                     if berths[booking.member_id] and berths[booking.member_id].room == room.name]}
                      for room in trip.rooms],
            "unplaced": [_occupant(trip, record, booking) for booking in bookings
                         if not berths[booking.member_id]],
        }
    own = berths.get(viewer.id)
    if own is None:
        return {"room": None, "mates": []}
    mates = []
    for booking in bookings:
        berth = berths[booking.member_id]
        if berth is None or berth.room != own.room:
            continue
        if booking.member_id != viewer.id:
            mates.append({"name": _member(record, booking).short_name})
        if booking.guest_name:
            mates.append({"name": Member(0, "", booking.guest_name, "", False).short_name})
    return {"room": own.room, "mates": mates}


def _occupant(trip: Trip, record: ClubRecord, booking: Booking) -> dict:
    member = _member(record, booking)
    berth = trip.berths.get(booking.member_id)
    return {"member_id": member.id, "name": member.name, "guest_name": booking.guest_name,
            "pinned": bool(berth and berth.pinned),
            "asked_for": list(trip.wishes.get(booking.member_id, []))}

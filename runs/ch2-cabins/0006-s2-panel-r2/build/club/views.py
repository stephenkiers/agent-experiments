"""How a trip looks to whoever asks.

- Everyone sees the trip and their own place (`me`).
- A member with a place also sees who else is going, as "Mary O.".
- Organisers see everyone going and waiting, with phone numbers and guests.
- Rooms: a member sees only their own, once rooms have been sent; organisers see the whole plan.
"""

from __future__ import annotations

from .cabins import mutual_pairs, room_mates, send_time, unplaced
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


def cabins_for_member(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    cabins = trip.cabins
    if trip.cancelled or not cabins.sent or not trip.is_going(viewer.id) or viewer.id not in cabins.beds:
        return {"room": None, "mates": []}
    return {"room": cabins.beds[viewer.id][0],
            "mates": [{"name": name} for name in room_mates(places.record, trip, viewer.id)]}


def cabins_for_organiser(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    """The whole plan, draft or sent, with what each person asked for and what is not met."""
    cabins = trip.cabins
    record = places.record

    def line(booking: Booking) -> dict:
        wish = cabins.wishes.get(booking.member_id, {})
        return {**_organiser_line(record, booking), "asked_for": list(wish.get("with", [])),
                "needs_accessible": bool(wish.get("accessible")),
                "placed_by_hand": booking.member_id in cabins.placed}

    def in_room(name: str) -> list[dict]:
        return [line(b) for b in trip.going if cabins.beds.get(b.member_id, (None,))[0] == name]

    def split(pair: list[int]) -> bool:
        first, second = pair
        beds = [cabins.beds.get(member) for member in pair]
        both_going = trip.is_going(first) and trip.is_going(second)
        return both_going and (None in beds or beds[0][0] != beds[1][0])

    without = unplaced(trip)
    return {
        "rooms": [{"name": room.name, "beds": room.beds, "accessible": room.accessible,
                   "occupants": in_room(room.name)} for room in cabins.rooms],
        "unplaced": [line(booking) for booking in trip.going if booking.member_id in without],
        "unmet_wishes": [pair for pair in sorted(sorted(p) for p in mutual_pairs(record, trip)) if split(pair)],
        "together": [list(group) for group in cabins.together],
        "sent": cabins.sent,
        "sends_at": write_time(send_time(places, trip)),
    }


def _organiser_line(record: ClubRecord, booking: Booking) -> dict:
    member = _member(record, booking)
    return {"member_id": member.id, "name": member.name, "phone": member.phone,
            "guest_name": booking.guest_name}


def _member(record: ClubRecord, booking: Booking) -> Member:
    return record.member(booking.member_id) or Member(booking.member_id, "", "Former member", "", False, False)

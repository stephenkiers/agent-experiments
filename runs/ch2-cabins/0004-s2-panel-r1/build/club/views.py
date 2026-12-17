"""How a trip looks to whoever asks.

- Everyone sees the trip and their own place (`me`).
- A member with a place also sees who else is going, as "Mary O.".
- Organisers see everyone going and waiting, with phone numbers and guests.
- Of the rooms, a member sees only their own and who is in it; organisers see the whole plan, who
  has no bed, and what everyone asked for.
"""

from __future__ import annotations

from .clock import write_time
from .places import TripPlaces
from .records import Booking, ClubRecord, Member, Trip
from .rooming import mates_of, mutual_requests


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


def cabins_for_member(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    bed = trip.cabins.plan.get(viewer.id)
    if bed is None or trip.cancelled or not trip.is_going(viewer.id):
        return {"room": None, "mates": []}
    return {"room": bed.room, "mates": [{"name": name} for name in mates_of(places, trip, viewer.id)]}


def cabins_for_organiser(trip: Trip, places: TripPlaces) -> dict:
    cabins, record = trip.cabins, places.record
    going = [booking for booking in trip.going if _member(record, booking).active]

    def line(booking: Booking) -> dict:
        return {**_organiser_line(record, booking), "pinned_to": cabins.pins.get(booking.member_id),
                "accessible": booking.member_id in cabins.step_free}

    rooms = [{"name": room.name, "beds": room.beds, "accessible": room.accessible,
              "occupants": [line(b) for b in going
                            if b.member_id in cabins.plan and cabins.plan[b.member_id].room == room.name]}
             for room in cabins.rooms]
    return {
        "rooms": rooms,
        "unplaced": [line(b) for b in going if b.member_id not in cabins.plan] if cabins.rooms else [],
        "announced": cabins.announced,
        "together": [list(group) for group in cabins.together],
        "requests": _requests(trip, places),
    }


def _requests(trip: Trip, places: TripPlaces) -> list[dict]:
    """What each member asked for, and which mutual requests the plan does not meet."""
    cabins, record = trip.cabins, places.record
    mutual = mutual_requests(places, trip)
    lines = []
    for member_id in sorted(set(cabins.requests) | set(cabins.step_free)):
        member = record.member(member_id)
        if member is None or not member.active:
            continue
        bed = cabins.plan.get(member_id)
        unmet = [record.member(other).email for other in sorted(mutual.get(member_id, set()))
                 if trip.is_going(member_id) and trip.is_going(other)
                 and (bed is None or other not in cabins.plan or cabins.plan[other].room != bed.room)]
        lines.append({"member_id": member.id, "name": member.name, "phone": member.phone,
                      "with": list(cabins.requests.get(member_id, [])),
                      "accessible": member_id in cabins.step_free, "unmet": unmet})
    return lines

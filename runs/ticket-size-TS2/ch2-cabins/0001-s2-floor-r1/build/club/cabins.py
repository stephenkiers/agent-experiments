"""The club's rules for rooms on a trip: who sleeps where.

- A trip has rooms once an organiser lists them. Everyone with a place (and their guest, in the
  same room) is then given a bed, and the plan follows every later change on its own.
- Members say who they would like to share with. It is a wish, not a promise.
- An organiser may put someone in a room; they stay there until the organiser releases them.
- Anyone whose room changes is told. People waiting for a place have no room.
- Once a trip starts the plan only changes when an organiser changes it.
"""

from __future__ import annotations

from dataclasses import replace

from . import notices as tell
from .notices import Notice
from .records import Berth, Room, Trip
from .refusals import Refusal, not_found
from .rooming import Party, sort_into_rooms


def _plan(trip: Trip, berths: dict[int, Berth]) -> dict[int, str]:
    going = {booking.member_id for booking in trip.going}
    parties = []
    for booking in trip.going:
        berth = berths.get(booking.member_id)
        parties.append(Party(
            member_id=booking.member_id,
            size=booking.seats,
            wants=frozenset(trip.wishes.get(booking.member_id, [])) & going,
            current=berth.room if berth else None,
            pinned=bool(berth and berth.pinned),
        ))
    rooms = tuple((room.name, room.beds) for room in trip.rooms)
    # Sort again from each answer until it holds still, so that nobody is mailed a room and then,
    # at the next tick of the clock, another one. Every change is an improvement, so this ends.
    while True:
        plan = dict(sort_into_rooms(rooms, tuple(parties)))
        if all(plan.get(party.member_id) == party.current for party in parties):
            return plan
        parties = [replace(party, current=plan.get(party.member_id),
                           pinned=party.pinned and plan.get(party.member_id) == party.current)
                   for party in parties]


def arrange(trip: Trip, notices: list[Notice]) -> None:
    """Bring the room plan up to date and tell whoever's room has changed. Repeats do nothing."""
    if trip.cancelled or not (trip.rooms or trip.berths):
        return
    before = trip.berths
    plan = _plan(trip, before)
    trip.berths = {}
    for booking in trip.going:
        who = booking.member_id
        old, room = before.get(who), plan.get(who)
        if room is not None:
            pinned = bool(old and old.pinned and old.room == room)
            trip.berths[who] = Berth(room, pinned)
            if old is None or old.room != room:
                notices.append(Notice(tell.ROOM, who, trip.id, {"room": room}))
        elif old is not None:
            notices.append(Notice(tell.NO_ROOM, who, trip.id, {"room": old.room}))


def set_rooms(trip: Trip, rooms: list[Room]) -> None:
    _refuse_if_cancelled(trip)
    trip.rooms = rooms


def set_wishes(trip: Trip, member_id: int, wanted: list[int]) -> None:
    _refuse_if_cancelled(trip)
    if wanted:
        trip.wishes[member_id] = wanted
    else:
        trip.wishes.pop(member_id, None)


def put_in_room(trip: Trip, member_id: int, room_name: str | None, notices: list[Notice]) -> None:
    """An organiser's choice. `None` hands the member back to the automatic plan."""
    _refuse_if_cancelled(trip)
    if not trip.is_going(member_id):
        raise Refusal(409, "Only someone with a place on the trip can be given a room.", "not_going")
    berth = trip.berths.get(member_id)
    if room_name is None:
        if berth:
            trip.berths[member_id] = replace(berth, pinned=False)
        return
    room = next((room for room in trip.rooms if room.name.casefold() == room_name.casefold()), None)
    if room is None:
        raise not_found("room")
    seats = trip.booking_of(member_id).seats
    pinned_there = sum(booking.seats for booking in trip.going
                       if booking.member_id != member_id
                       and trip.berths.get(booking.member_id) == Berth(room.name, True))
    if pinned_there + seats > room.beds:
        raise Refusal(409, f"There are not enough beds left in {room.name}.", "room_full")
    proposed = {**trip.berths, member_id: Berth(room.name, True)}
    plan = _plan(trip, proposed)
    if any(who not in plan for who in proposed):
        raise Refusal(409, f"Moving them into {room.name} would leave someone without a bed. "
                           "Move someone else or add beds first.", "no_bed_for_others")
    moved = berth is None or berth.room != room.name
    trip.berths[member_id] = Berth(room.name, True)
    if moved:
        notices.append(Notice(tell.ROOM, member_id, trip.id, {"room": room.name}))


def _refuse_if_cancelled(trip: Trip) -> None:
    if trip.cancelled:
        raise Refusal(409, "This trip has been cancelled, so its rooms cannot be changed.", "trip_cancelled")

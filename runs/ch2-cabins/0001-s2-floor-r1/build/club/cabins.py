"""The club's rules for rooms on a trip with beds.

- An organiser gives a trip its rooms. Everyone with a place (and their guest) is then sorted into
  them, and sorted again whenever the rooms, the places, the wishes or an organiser's moves change.
  Nobody on the waiting list has a bed.
- A member with a booking may say who they would like to share with.
- An organiser may put a member in a room; the sorting leaves them there.
- Rooms are mailed at the time reminders go out. From then on anyone whose room changes is told at
  once, and nobody who has been told is moved just to meet a wish.
- Once a trip has started or is cancelled its rooms stay as they are.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from . import notices as tell
from .notices import Notice
from .records import Booking, Cabins, Member, Room, Trip
from .refusals import Refusal, bad_request
from .roomsort import Party, sort_into_rooms

if TYPE_CHECKING:
    from .places import TripPlaces

LATEST_ANNOUNCEMENT = timedelta(hours=12)  # before the start, whatever the reminder settings


# ----- what people ask for --------------------------------------------------------------------------

def set_rooms(trip: Trip, rooms: list[Room], now: datetime) -> None:
    _refuse_if_closed(trip, now)
    cabins = trip.cabins
    cabins.rooms = rooms
    names = {room.name for room in rooms}
    cabins.pinned = {m: room for m, room in cabins.pinned.items() if room in names}
    cabins.assigned = {m: room for m, room in cabins.assigned.items() if room in names}


def set_wishes(trip: Trip, member: Member, friends: list[Member], now: datetime) -> None:
    """Replaces what the member asked for before; an empty list means no preference."""
    _refuse_if_closed(trip, now)
    if not trip.booking_of(member.id):
        raise Refusal(409, "Please sign up for this trip before saying who to share with.", "not_signed_up")
    if any(friend.id == member.id for friend in friends):
        raise bad_request("Please list the other people you would like to share with, not yourself.",
                          "wish_for_self")
    trip.cabins.wishes[member.id] = list(dict.fromkeys(friend.id for friend in friends))


def pin(trip: Trip, member: Member, room_name: str | None, now: datetime) -> None:
    """An organiser puts a member in a room, or (None) leaves it to the sorting again."""
    _refuse_if_closed(trip, now)
    cabins = trip.cabins
    if room_name is None:
        cabins.pinned.pop(member.id, None)
        return
    room = cabins.room(room_name)
    if room is None:
        raise Refusal(404, "This trip has no room of that name.", "room_not_found")
    booking = next((b for b in trip.going if b.member_id == member.id), None)
    if booking is None:
        raise Refusal(409, "Only someone with a place on the trip can be given a room.", "no_place")
    others = sum(b.seats for b in trip.going
                 if b.member_id != member.id and cabins.pinned.get(b.member_id) == room.name)
    if others + booking.seats > room.beds:
        raise Refusal(409, "There are not enough beds left in that room. Move someone out of it first.",
                      "room_full")
    cabins.pinned[member.id] = room.name


def forget_booking(trip: Trip, member_id: int) -> None:
    """Someone has left the trip: their wishes and room go with them."""
    cabins = trip.cabins
    for held in (cabins.wishes, cabins.pinned, cabins.assigned, cabins.told):
        held.pop(member_id, None)


# ----- what happens by itself -----------------------------------------------------------------------

def keep_sorted(trip: Trip, places: TripPlaces, reminder_at: datetime) -> None:
    """Bring the plan up to date and tell anyone who is due to hear. Repeats do nothing."""
    cabins = trip.cabins
    if not cabins.rooms and not cabins.told:
        return
    _sort_if_anything_changed(trip)
    announce_at = min(reminder_at, trip.starts_at - LATEST_ANNOUNCEMENT)
    if places.now >= announce_at:
        _tell_new_rooms(trip, places)


def _sort_if_anything_changed(trip: Trip) -> None:
    """Sorting takes a while and the clock is watched constantly, so only sort on fresh facts."""
    cabins = trip.cabins
    going = {booking.member_id for booking in trip.going}
    facts = json.dumps([
        [[room.name, room.beds] for room in cabins.rooms],
        [[b.member_id, b.seats, sorted(going.intersection(cabins.wishes.get(b.member_id, []))),
          cabins.pinned.get(b.member_id)] for b in trip.going],
    ])
    if facts == cabins.sorted_for:
        return
    cabins.pinned = _pins_that_fit(trip.going, cabins)
    parties = [Party(b.member_id, b.seats, frozenset(cabins.wishes.get(b.member_id, [])) & going,
                     cabins.pinned.get(b.member_id), cabins.told.get(b.member_id),
                     cabins.assigned.get(b.member_id))
               for b in trip.going]
    cabins.assigned = sort_into_rooms(parties, {room.name: room.beds for room in cabins.rooms}, trip.id)
    cabins.sorted_for = facts


def _pins_that_fit(going: list[Booking], cabins: Cabins) -> dict[int, str]:
    """A pin gives way if the room has shrunk, or a guest has since joined and there is no bed."""
    free = {room.name: room.beds for room in cabins.rooms}
    kept = {}
    for booking in going:
        room = cabins.pinned.get(booking.member_id)
        if room in free and booking.seats <= free[room]:
            free[room] -= booking.seats
            kept[booking.member_id] = room
    return kept


def _tell_new_rooms(trip: Trip, places: TripPlaces) -> None:
    cabins = trip.cabins
    going = {booking.member_id for booking in trip.going}
    cabins.told = {m: room for m, room in cabins.told.items() if m in going}
    for booking in trip.going:
        member_id = booking.member_id
        room, told = cabins.assigned.get(member_id), cabins.told.get(member_id)
        if room == told:
            continue
        if room is None:
            del cabins.told[member_id]
            places.notices.append(Notice(tell.NO_ROOM, member_id, trip.id, {"room": told}))
        else:
            cabins.told[member_id] = room
            names = [name for _, name in roommates(trip, places, member_id)]
            sharing = f"Sharing with you: {', '.join(names)}" if names else "Nobody else is in it yet."
            places.notices.append(Notice(tell.ROOM, member_id, trip.id, {"room": room, "sharing": sharing}))


# ----- reading the plan -----------------------------------------------------------------------------

def roommates(trip: Trip, places: TripPlaces, member_id: int) -> list[tuple[int, str]]:
    """Everyone else in this member's room, guests included, named as members see each other."""
    assigned = trip.cabins.assigned
    room = assigned.get(member_id)
    found = []
    for booking in trip.going:
        if room is None or assigned.get(booking.member_id) != room:
            continue
        if booking.member_id != member_id:
            member = places.record.member(booking.member_id)
            found.append((booking.member_id, member.short_name if member else "Former member"))
        if booking.guest_name:
            found.append((booking.member_id, booking.guest_name))
    return found


def _refuse_if_closed(trip: Trip, now: datetime) -> None:
    if trip.cancelled:
        raise Refusal(409, "This trip has been cancelled.", "trip_cancelled")
    if trip.has_started(now):
        raise Refusal(409, "This trip has already started, so its rooms can no longer be changed.",
                      "trip_started")

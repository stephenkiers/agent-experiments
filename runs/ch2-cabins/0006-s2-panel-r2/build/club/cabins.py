"""The club's rules for rooms: wishes, groups, placing by hand, and telling people.

- Until the rooms are *sent* (`room_mail_days` before the trip, or when an organiser sends them),
  the plan is a draft: it is sorted afresh whenever anything changes and members see none of it.
- Once sent, people stay put. A member is mailed only when their own room changes.
- Nothing changes once a trip has started or been cancelled.

`arrange_rooms` is safe to call at any time and repeats do nothing; the timed work calls it before
and after every request, so no other code needs to remember that the plan wants sorting again.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from . import notices as tell
from .membership import find_member_by_address
from .notices import Notice
from .places import TripPlaces
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .seating import Room, Sleeper, draft_plan, settled_plan

SPREAD = "spread"


# ----- what members and organisers ask for --------------------------------------------------------

def set_wishes(places: TripPlaces, trip: Trip, member: Member, addresses: list[str] | None,
               accessible: bool | None) -> None:
    """Keep a member's wishes for this trip. Whoever they name, known or not, is kept alike."""
    _refuse_if_closed(places, trip)
    if addresses is not None and len(addresses) > places.settings.max_bunkmates:
        raise bad_request(f"You can name no more than {places.settings.max_bunkmates} people to share with.",
                          "too_many_bunkmates")
    wish = trip.cabins.wishes.setdefault(member.id, {"with": [], "accessible": False})
    if addresses is not None:
        wish["with"] = addresses
    if accessible is not None:
        wish["accessible"] = accessible


def replace_rooms(places: TripPlaces, trip: Trip, rooms: list[Room]) -> None:
    _refuse_if_closed(places, trip)
    trip.cabins.rooms = rooms


def place_by_hand(places: TripPlaces, trip: Trip, member: Member, room_name: str | None) -> None:
    """An organiser's placement beats every rule and wish, but never overfills a room."""
    _refuse_if_closed(places, trip)
    cabins = trip.cabins
    if room_name is None:
        cabins.placed.pop(member.id, None)
        return
    booking = trip.booking_of(member.id)
    if not trip.is_going(member.id):
        raise Refusal(409, "That member has no place on this trip, so cannot be given a bed.", "not_going")
    room = cabins.room(room_name)
    if room is None:
        raise not_found("room")
    taken = sum(_seats(trip, other) for other, (where, _) in cabins.beds.items()
                if where == room.name and other != member.id)
    if taken + booking.seats > room.beds:
        raise Refusal(409, f"There is no free bed in {room.name}.", "room_full")
    cabins.placed[member.id] = room.name
    cabins.beds[member.id] = (room.name, booking.seats)


def keep_together(places: TripPlaces, trip: Trip, member_ids: list[int]) -> None:
    """Make a must-stay-together group; groups that share a member become one."""
    _refuse_if_closed(places, trip)
    merged = list(member_ids)
    others = []
    for group in trip.cabins.together:
        if set(group) & set(member_ids):
            merged += [member for member in group if member not in merged]
        else:
            others.append(group)
    trip.cabins.together = others + [merged]


def release_from_groups(places: TripPlaces, trip: Trip, member_ids: list[int]) -> None:
    _refuse_if_closed(places, trip)
    left = [[member for member in group if member not in member_ids] for group in trip.cabins.together]
    trip.cabins.together = [group for group in left if len(group) > 1]


def send_now(places: TripPlaces, trip: Trip) -> None:
    """Tell members their rooms without waiting for the usual day."""
    _refuse_if_closed(places, trip)
    if not trip.cabins.rooms:
        raise Refusal(409, "Enter the rooms for this trip before sending them out.", "no_rooms")
    arrange_rooms(places, trip)  # the draft as it now stands is what gets sent
    trip.cabins.sent = True


def _refuse_if_closed(places: TripPlaces, trip: Trip) -> None:
    if not trip.is_open(places.now):
        raise Refusal(409, "This trip has started or been cancelled, so its rooms can no longer change.",
                      "trip_closed")


# ----- sorting and telling ------------------------------------------------------------------------

def send_time(places: TripPlaces, trip: Trip) -> datetime:
    """`room_mail_days` before the trip's day, at `reminder_hour`:00 club time."""
    settings = places.settings
    day = trip.starts_at.astimezone(settings.zone).date() - timedelta(days=settings.room_mail_days)
    local = datetime(day.year, day.month, day.day, settings.reminder_hour, tzinfo=settings.zone)
    return local.astimezone(trip.starts_at.tzinfo)


def arrange_rooms(places: TripPlaces, trip: Trip) -> None:
    cabins = trip.cabins
    if not cabins.rooms and not cabins.beds and not cabins.told:
        return  # not a hut trip
    sleepers = _sleepers(trip)
    _drop_placements_that_cannot_hold(trip)
    mutual = mutual_pairs(places.record, trip)
    spread = places.settings.cabin_fill == SPREAD
    if cabins.sent:
        beds = settled_plan(cabins.rooms, sleepers, mutual, cabins.together, cabins.placed, spread,
                            cabins.beds)
        _keep_beds(trip, beds)
    else:
        # Sorting afresh is the costly part, so only do it when something it depends on has changed.
        inputs = json.dumps([[vars(room) for room in cabins.rooms], [vars(s) for s in sleepers],
                             sorted(sorted(pair) for pair in mutual), cabins.together,
                             list(cabins.placed.items()), spread])
        if inputs != cabins.drafted_from:
            _keep_beds(trip, draft_plan(cabins.rooms, sleepers, mutual, cabins.together, cabins.placed, spread))
            cabins.drafted_from = inputs
        cabins.sent = bool(cabins.rooms) and places.now >= send_time(places, trip)
    if cabins.sent:
        _tell_changes(places, trip)


def _sleepers(trip: Trip) -> list[Sleeper]:
    """Those with a place, in the order they got it."""
    wishes = trip.cabins.wishes
    return [Sleeper(booking.member_id, booking.seats, bool(wishes.get(booking.member_id, {}).get("accessible")))
            for booking in trip.going]


def _seats(trip: Trip, member_id: int) -> int:
    booking = trip.booking_of(member_id)
    return booking.seats if booking else 0


def _keep_beds(trip: Trip, beds: dict[int, str]) -> None:
    trip.cabins.beds = {booking.member_id: (beds[booking.member_id], booking.seats)
                        for booking in trip.going if booking.member_id in beds}


def _drop_placements_that_cannot_hold(trip: Trip) -> None:
    """A placement ends if the member leaves the trip, or the room goes or loses the beds for it."""
    cabins = trip.cabins
    taken: dict[str, int] = {}
    for member_id, room_name in list(cabins.placed.items()):
        room = cabins.room(room_name)
        seats = _seats(trip, member_id) if trip.is_going(member_id) else 0
        if not seats or room is None or taken.get(room.name, 0) + seats > room.beds:
            del cabins.placed[member_id]
        else:
            taken[room.name] = taken.get(room.name, 0) + seats
            cabins.placed[member_id] = room.name  # as the room list now spells it


def mutual_pairs(record: ClubRecord, trip: Trip) -> set[frozenset[int]]:
    """Pairs of members who each named the other. A wish on one side only does nothing."""
    named: dict[int, set[int]] = {}
    for member_id, wish in trip.cabins.wishes.items():
        found = (find_member_by_address(record, address) for address in wish["with"])
        named[member_id] = {member.id for member in found if member and member.id != member_id}
    return {frozenset((member, other)) for member, others in named.items() for other in others
            if member in named.get(other, ())}


def room_mates(record: ClubRecord, trip: Trip, member_id: int) -> list[str]:
    """The others in this member's room, guests included, as 'Mary O.'."""
    room = trip.cabins.beds[member_id][0]
    names = []
    for booking in trip.going:
        other = booking.member_id
        if other == member_id or trip.cabins.beds.get(other, (None,))[0] != room:
            continue
        names.append(record.members[other].short_name)
        if booking.guest_name:
            names.append(Member(0, "", booking.guest_name, "", False).short_name)
    return names


def unplaced(trip: Trip) -> list[int]:
    return [booking.member_id for booking in trip.going if booking.member_id not in trip.cabins.beds]


def _tell_changes(places: TripPlaces, trip: Trip) -> None:
    cabins = trip.cabins
    for member_id in list(cabins.told):
        if not trip.is_going(member_id):
            del cabins.told[member_id]  # they left the trip; the trip's own mails cover that
        elif member_id not in cabins.beds:
            del cabins.told[member_id]
            places.notices.append(Notice(tell.NO_BED, member_id, trip.id))
    for member_id, (room, _) in cabins.beds.items():
        if cabins.told.get(member_id) != room:
            cabins.told[member_id] = room
            mates = room_mates(places.record, trip, member_id)
            sharing = f"Sharing it with you: {', '.join(mates)}." if mates else "Nobody else is in it at the moment."
            places.notices.append(Notice(tell.ROOM, member_id, trip.id, {"room": room, "sharing": sharing}))
    without = unplaced(trip)
    if set(without) - set(cabins.alerted):
        names = "\n".join(places.record.members[member_id].name for member_id in without)
        places.notices.append(Notice(tell.UNPLACED, None, trip.id, {"unplaced": names}))
    cabins.alerted = without

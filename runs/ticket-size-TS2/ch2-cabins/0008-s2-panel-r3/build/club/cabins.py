"""Rooms on a trip: what organisers and members may change, and who must be told.

The sorting itself is in `sorting.py`. Nothing here sends mail: after any piece of work,
`announce` compares each person's room with the one they were last told and adds notices.
Once a trip has started or is cancelled, its plan is frozen.
"""

from __future__ import annotations

from datetime import datetime

from . import notices as tell
from .membership import same_address
from .notices import Notice
from .records import ClubRecord, Member, Room, Trip
from .refusals import Refusal, bad_request, not_found
from .sorting import free_beds, units_of


def refuse_if_frozen(trip: Trip, now: datetime) -> None:
    if not trip.is_open(now):
        raise Refusal(409, "This trip has started or been cancelled, so its rooms can no longer change.",
                      "rooms_frozen")


def read_rooms(body: dict) -> list[Room]:
    given = body.get("rooms")
    if not isinstance(given, list) or not all(isinstance(item, dict) for item in given):
        raise bad_request("Please give the rooms as a list, each with a name and a number of beds.", "rooms_bad")
    rooms: list[Room] = []
    for item in given:
        name, beds, accessible = item.get("name"), item.get("beds"), item.get("accessible", False)
        if not isinstance(name, str) or not name.strip():
            raise bad_request("Every room needs a name.", "room_name_required")
        if isinstance(beds, bool) or not isinstance(beds, int) or beds < 0:
            raise bad_request("Every room needs a whole number of beds.", "beds_bad")
        if not isinstance(accessible, bool):
            raise bad_request("Whether a room is accessible must be true or false.", "accessible_bad")
        if _find_room(rooms, name):
            raise bad_request(f"Two rooms are both called {name.strip()}.", "room_name_taken")
        rooms.append(Room(name.strip(), beds, accessible))
    return rooms


def replace_rooms(trip: Trip, rooms: list[Room]) -> None:
    """People follow their room by name; those whose room has gone are sorted again."""
    for places in (trip.beds, trip.pins, trip.told):
        for member_id, name in list(places.items()):
            room = _find_room(rooms, name)
            if room:
                places[member_id] = room.name
    trip.rooms = rooms


def read_addresses(body: dict, own_address: str, limit: int) -> list[str] | None:
    """The addresses a member named, or None if the request does not mention them. Addresses
    are never checked against the membership, so a reply cannot reveal who belongs."""
    if "with" not in body:
        return None
    given = body["with"]
    if not isinstance(given, list) or not all(isinstance(item, str) for item in given):
        raise bad_request("Please list the email addresses of the people you would like to share with.",
                          "with_bad")
    addresses = dict.fromkeys(same_address(item) for item in given)
    addresses.pop("", None)
    addresses.pop(same_address(own_address), None)
    if len(addresses) > limit:
        raise bad_request(f"You can name at most {limit} people to share with.", "too_many_bunkmates")
    return list(addresses)


def record_wishes(trip: Trip, member: Member, addresses: list[str] | None, step_free: bool | None) -> None:
    """Each part given replaces what the member said before; a part left out is kept."""
    if addresses is not None:
        trip.wishes[member.id] = addresses
    if step_free is not None:
        trip.step_free = [m for m in trip.step_free if m != member.id]
        if step_free:
            trip.step_free.append(member.id)


def set_together(trip: Trip, member_ids: list[int]) -> None:
    """A new group replaces any group sharing a member with it; one person alone just leaves
    their group. Someone placed by hand brings the rest of the group to that room."""
    pinned = {trip.pins[m] for m in member_ids if m in trip.pins}
    if len(member_ids) > 1 and pinned:
        if len(pinned) > 1:
            raise Refusal(409, "You have placed these people in different rooms; lift a placement first.",
                          "placements_differ")
        present = tuple(b.member_id for b in trip.going if b.member_id in member_ids)
        seats = sum(b.seats for b in trip.going if b.member_id in present)
        room = _find_room(trip.rooms, pinned.pop())
        _refuse_if_no_room_for(trip, room, present, seats)
        for member_id in present:
            trip.beds[member_id] = trip.pins[member_id] = room.name
    trip.together = [group for group in trip.together if not set(group) & set(member_ids)]
    if len(member_ids) > 1:
        trip.together.append(member_ids)


def place(trip: Trip, member_id: int, room_name: str | None) -> None:
    """The organiser's own placement, with the rest of the member's group; None lifts it."""
    unit = next((u for u in units_of(trip) if member_id in u.members), None)
    if unit is None:
        if room_name is None:
            return
        raise Refusal(409, "That member does not have a place on this trip.", "not_going")
    if room_name is None:
        for other in unit.members:
            trip.pins.pop(other, None)
        return
    room = _find_room(trip.rooms, room_name)
    if room is None:
        raise not_found("room")
    _refuse_if_no_room_for(trip, room, unit.members, unit.seats)
    for other in unit.members:
        trip.beds[other] = trip.pins[other] = room.name


def forget_member(trip: Trip, member_id: int) -> None:
    """Someone leaving the club takes their wishes and health note with them."""
    trip.wishes.pop(member_id, None)
    trip.step_free = [m for m in trip.step_free if m != member_id]
    trip.together = [rest for rest in ([m for m in group if m != member_id] for group in trip.together)
                     if len(rest) > 1]


def mates_of(record: ClubRecord, trip: Trip, member_id: int) -> list[str]:
    """The others in a member's room as 'Mary O.', guests included."""
    room = trip.beds.get(member_id)
    names = []
    for booking in trip.going:
        if room is None or trip.beds.get(booking.member_id) != room:
            continue
        member = record.member(booking.member_id)
        if member and member.id != member_id:
            names.append(member.short_name)
        if booking.guest_name:
            names.append(Member(0, "", booking.guest_name, "", False).short_name)
    return names


def announce(trip: Trip, notices: list[Notice]) -> None:
    """Tell exactly those whose own room is not the one they were last told."""
    going = {booking.member_id for booking in trip.going}
    for member_id, old in list(trip.told.items()):
        if member_id not in trip.beds:
            del trip.told[member_id]
            if member_id in going:  # someone who left the trip needs no word about rooms
                notices.append(Notice(tell.NO_ROOM, member_id, trip.id, {"room": old}))
    for member_id, room in trip.beds.items():
        if trip.told.get(member_id) != room:
            moved_only_in_spelling = trip.told.get(member_id, "").casefold() == room.casefold()
            trip.told[member_id] = room
            if not moved_only_in_spelling:
                notices.append(Notice(tell.ROOM, member_id, trip.id, {"room": room}))


def _find_room(rooms: list[Room], name: str) -> Room | None:
    wanted = name.strip().casefold()
    return next((room for room in rooms if room.name.casefold() == wanted), None)


def _refuse_if_no_room_for(trip: Trip, room: Room, members: tuple[int, ...], seats: int) -> None:
    if free_beds(trip, room, ignoring=members) < seats:
        raise Refusal(409, f"{room.name} does not have enough free beds, so nothing has changed.", "room_full")

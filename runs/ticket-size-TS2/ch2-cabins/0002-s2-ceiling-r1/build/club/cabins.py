"""The club's rules for cabins: rooms, bunkmate requests, organiser placements, and who is told.

The sorting itself is in `seating.py`. Room mails are decided once, after all of a piece of work
has been done (`announce_rooms`), so nobody is mailed about a room they were only passing through.
"""

from __future__ import annotations

from . import notices as tell
from .membership import find_member_by_address, same_address
from .notices import Notice
from .places import TripPlaces
from .records import Bed, ClubRecord, Member, Room, Trip
from .refusals import Refusal, bad_request, not_found
from .seating import Seating


def settle(places: TripPlaces, trip: Trip) -> None:
    """Bring the trip's room plan up to date. Safe to call at any time."""
    if trip.cancelled:
        return
    _seating(places, trip).sort()


def _seating(places: TripPlaces, trip: Trip) -> Seating:
    seats = {booking.member_id: booking.seats for booking in trip.going}
    return Seating(trip.cabins, seats, _mutual_requests(places.record, trip, seats), places.settings.cabin_fill)


def _mutual_requests(record: ClubRecord, trip: Trip, seats: dict[int, int]) -> dict[int, set[int]]:
    asked: dict[int, set[int]] = {}
    for member_id, addresses in trip.cabins.wishes.items():
        if member_id not in seats:
            continue
        found = (find_member_by_address(record, address) for address in addresses)
        asked[member_id] = {other.id for other in found if other and other.id in seats and other.id != member_id}
    return {member_id: {other for other in others if member_id in asked.get(other, ())}
            for member_id, others in asked.items()}


def _refuse_if_cancelled(trip: Trip) -> None:
    if trip.cancelled:
        raise Refusal(409, "This trip has been cancelled, so its rooms cannot be changed.", "trip_cancelled")


# ----- what organisers do ------------------------------------------------------------------------

def read_rooms(body: dict) -> list[Room]:
    given = body.get("rooms")
    if not isinstance(given, list) or not all(isinstance(item, dict) for item in given):
        raise bad_request("Please give the rooms as a list.", "rooms_bad")
    rooms = []
    for item in given:
        name, beds, accessible = item.get("name"), item.get("beds"), item.get("accessible", False)
        if not isinstance(name, str) or not name.strip():
            raise bad_request("Every room needs a name.", "room_name_bad")
        if isinstance(beds, bool) or not isinstance(beds, int) or beds < 1:
            raise bad_request("Every room needs a whole number of beds, at least one.", "room_beds_bad")
        if not isinstance(accessible, bool):
            raise bad_request("Whether a room is accessible must be true or false.", "room_accessible_bad")
        rooms.append(Room(name.strip(), beds, accessible))
    if len({room.name.casefold() for room in rooms}) != len(rooms):
        raise bad_request("Two rooms on a trip cannot have the same name.", "room_name_taken")
    return rooms


def set_rooms(places: TripPlaces, trip: Trip, rooms: list[Room]) -> None:
    _refuse_if_cancelled(trip)
    trip.cabins.rooms = rooms
    settle(places, trip)


def place(places: TripPlaces, trip: Trip, member: Member, room_name: str | None) -> None:
    """Put a member (with their whole group) in a room for good, or lift that with no room."""
    _refuse_if_cancelled(trip)
    settle(places, trip)
    seating = _seating(places, trip)
    if room_name is None:
        group = next((group for group in trip.cabins.groups if member.id in group), [member.id])
        trip.cabins.placed -= set(group)
    else:
        if room_name not in seating.rooms:
            raise not_found("room")
        if member.id not in seating.seats:
            raise Refusal(409, "That member does not have a place on this trip.", "not_going")
        _pin(seating, seating.unit_of(member.id), room_name)
    settle(places, trip)


def _pin(seating: Seating, unit: tuple[int, ...], room_name: str) -> None:
    if seating.free(room_name, ignoring=unit) < seating.size(unit):
        raise Refusal(409, "There are not enough free beds in that room.", "room_full")
    seating.put(unit, room_name)
    seating.plan.placed.update(unit)


def keep_together(places: TripPlaces, trip: Trip, member_ids: list[int]) -> None:
    """These members must share a room. Groups that overlap become one; one name alone leaves its group."""
    _refuse_if_cancelled(trip)
    settle(places, trip)
    plan = trip.cabins
    if len(member_ids) == 1:
        remaining = ([m for m in group if m != member_ids[0]] for group in plan.groups)
        plan.groups = [group for group in remaining if len(group) > 1]
    else:
        overlapping = [group for group in plan.groups if set(group) & set(member_ids)]
        merged = list(dict.fromkeys(member_ids + [m for group in overlapping for m in group]))
        others = [group for group in plan.groups if group not in overlapping]
        _take_placement_along(places, trip, merged)
        plan.groups = others + [merged]
    settle(places, trip)


def _take_placement_along(places: TripPlaces, trip: Trip, group: list[int]) -> None:
    """If one of a new group has been placed, the whole group goes there, or nothing changes."""
    plan = trip.cabins
    rooms = {plan.beds[member_id].room for member_id in group if member_id in plan.placed}
    if not rooms:
        return
    if len(rooms) > 1:
        raise Refusal(409, "These people have been placed in different rooms. Lift a placement first.",
                      "placements_clash")
    seating = _seating(places, trip)
    _pin(seating, tuple(m for m in group if m in seating.seats), rooms.pop())


# ----- what members do ---------------------------------------------------------------------------

def request(places: TripPlaces, trip: Trip, member: Member, body: dict) -> None:
    """A member's wishes: who to share with (`with`) and whether they need no stairs (`accessible`).

    Whatever is left out stays as it was. Addresses nobody has are kept, so the reply cannot
    be used to find out who is in the club.
    """
    _refuse_if_cancelled(trip)
    if trip.has_started(places.now):
        raise Refusal(409, "This trip has already started, so it is too late to ask.", "trip_started")
    if "with" not in body and "accessible" not in body:
        raise bad_request("Please say who you would like to share with.", "with_required")
    addresses = _read_addresses(body, member, places.settings.max_bunkmates) if "with" in body else None
    accessible = body.get("accessible")
    if "accessible" in body and not isinstance(accessible, bool):
        raise bad_request("Whether you need an accessible room must be true or false.", "accessible_bad")

    plan = trip.cabins
    if addresses is not None:
        plan.wishes[member.id] = addresses
    if accessible is True:
        plan.needs_access.add(member.id)
    elif accessible is False:
        plan.needs_access.discard(member.id)
    settle(places, trip)
    if addresses is not None:
        _seating(places, trip).bring_together(member.id)


def _read_addresses(body: dict, member: Member, most: int) -> list[str]:
    given = body["with"]
    if not isinstance(given, list) or not all(isinstance(item, str) for item in given):
        raise bad_request("Please give the people you would like to share with as a list of email addresses.",
                          "with_bad")
    addresses = dict.fromkeys(same_address(item) for item in given)
    addresses.pop("", None)
    addresses.pop(same_address(member.email), None)
    if len(addresses) > most:
        raise bad_request(f"You can name no more than {most} people to share with.", "too_many_bunkmates")
    return list(addresses)


# ----- who sees what -----------------------------------------------------------------------------

def organiser_view(record: ClubRecord, trip: Trip) -> dict:
    plan = trip.cabins
    guests = {booking.member_id: booking.guest_name for booking in trip.going}

    def line(member_id: int) -> dict:
        member = record.member(member_id)
        return {"member_id": member_id, "name": member.name if member else "Former member",
                "phone": member.phone if member else "", "guest_name": guests.get(member_id),
                "placed": member_id in plan.placed, "needs_accessible": member_id in plan.needs_access}

    return {
        "rooms": [{"name": room.name, "beds": room.beds, "accessible": room.accessible,
                   "occupants": [line(m) for m, bed in _in_booking_order(trip) if bed.room == room.name]}
                  for room in plan.rooms],
        "unplaced": [line(b.member_id) for b in trip.going if b.member_id not in plan.beds]
        if not trip.cancelled else [],
        "together": [list(group) for group in plan.groups],
    }


def member_view(record: ClubRecord, trip: Trip, member: Member) -> dict:
    bed = trip.cabins.beds.get(member.id)
    if trip.cancelled or bed is None or not trip.is_going(member.id):
        return {"room": None, "mates": []}
    return {"room": bed.room, "mates": [{"name": name} for name in _mates(record, trip, member.id, bed)]}


def _in_booking_order(trip: Trip) -> list[tuple[int, Bed]]:
    beds = trip.cabins.beds
    return [(b.member_id, beds[b.member_id]) for b in trip.going if b.member_id in beds]


def _mates(record: ClubRecord, trip: Trip, member_id: int, bed: Bed) -> list[str]:
    others = (record.member(m) for m, other in _in_booking_order(trip)
              if m != member_id and other.room == bed.room)
    return [other.short_name for other in others if other]


# ----- telling people ----------------------------------------------------------------------------

def announce_rooms(places: TripPlaces) -> None:
    """Mail everyone whose room is not the one they were last told."""
    for trip in places.record.trips.values():
        if trip.cancelled:
            continue
        told = trip.cabins.told
        for member_id in [m for m in told if not trip.is_going(m)]:
            del told[member_id]  # if they come back, their room is news again
        for member_id, bed in _in_booking_order(trip):
            member = places.record.member(member_id)
            if told.get(member_id) == bed.room or not member or not member.active:
                continue
            kind = tell.ROOM_CHANGED if member_id in told else tell.ROOM
            told[member_id] = bed.room
            mates = ", ".join(_mates(places.record, trip, member_id, bed)) or "nobody else so far"
            places.notices.append(Notice(kind, member_id, trip.id, {"room": bed.room, "mates": mates}))

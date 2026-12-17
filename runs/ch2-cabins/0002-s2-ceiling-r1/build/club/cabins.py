"""Cabins: what organisers and members may do about rooms, what each sees, and who is mailed.

The sorting itself is in `seating.py`.
"""

from __future__ import annotations

from . import checks
from . import notices as tell
from .membership import same_address
from .notices import Notice
from .places import TripPlaces
from .records import ClubRecord, Member, Room, Seat, Trip
from .refusals import Refusal, bad_request, not_found
from .seating import bring_together, seat_everyone


# ----- keeping the plan up to date -------------------------------------------------------

def sort_trip(places: TripPlaces, trip: Trip) -> None:
    plan = trip.cabins
    # A placement lasts only while its person is going.
    plan.placed = {member_id: room for member_id, room in plan.placed.items() if trip.is_going(member_id)}
    if plan.rooms or plan.seats:
        seat_everyone(places.record, trip, places.settings.cabin_fill)


def sort_open_trips(places: TripPlaces) -> None:
    for trip in places.record.trips.values():
        if trip.is_open(places.now):
            sort_trip(places, trip)


def announce_rooms(places: TripPlaces) -> None:
    """Mail each person whose own room differs from the one they were last told."""
    for trip in places.record.trips.values():
        plan = trip.cabins
        if trip.cancelled or not (plan.seats or plan.told):
            continue
        for member_id in list(plan.told):
            if not trip.is_going(member_id):
                del plan.told[member_id]  # they left the trip, so there is nothing to tell
        for booking in trip.going:
            member_id = booking.member_id
            seat, told = plan.seats.get(member_id), plan.told.get(member_id)
            if seat and seat.room != told:
                mates = ", ".join(mate.short_name for mate in _mates(places.record, trip, member_id))
                places.notices.append(Notice(tell.ROOM, member_id, trip.id,
                                             {"room": seat.room, "mates": mates or "nobody else yet"}))
                plan.told[member_id] = seat.room
            elif not seat and told:
                places.notices.append(Notice(tell.NO_ROOM, member_id, trip.id, {"room": told}))
                del plan.told[member_id]


# ----- organisers ------------------------------------------------------------------------

def set_rooms(places: TripPlaces, trip: Trip, body: dict) -> None:
    """Replace the trip's rooms. Placements in rooms that no longer exist are lifted."""
    _refuse_if_cancelled(trip)
    given = body.get("rooms")
    if not isinstance(given, list) or any(not isinstance(item, dict) for item in given):
        raise bad_request("Please give the rooms as a list, each with a name and a number of beds.", "rooms_bad")
    rooms: list[Room] = []
    for item in given:
        name = checks.text(item, "name", "room's name")
        beds = checks.whole_number(item, "beds", "number of beds")
        if not name or beds < 1:
            raise bad_request("Each room needs a name and at least one bed.", "rooms_bad")
        if any(room.name.casefold() == name.casefold() for room in rooms):
            raise bad_request("Each room on a trip needs its own name.", "room_name_taken")
        rooms.append(Room(name, beds, checks.yes_or_no(item, "accessible", "accessible choice")))
    plan = trip.cabins
    plan.rooms = rooms
    plan.placed = {member_id: name for member_id, name in plan.placed.items() if plan.room(name)}
    sort_trip(places, trip)


def place(places: TripPlaces, trip: Trip, body: dict) -> Member:
    """Put someone (and whoever stays with them) in a room, or with no room, lift that."""
    _refuse_if_cancelled(trip)
    member = _member_named(places.record, body.get("member_id"))
    if "room" not in body:
        raise bad_request("Please give the room, or null to lift a placement.", "room_required")
    name = checks.text(body, "room", "room", required=False)
    plan = trip.cabins
    group = plan.group_of(member.id)
    if name is None:
        for member_id in group:
            plan.placed.pop(member_id, None)
        sort_trip(places, trip)
        bring_together(places.record, trip, places.settings.cabin_fill, member.id)
    else:
        room = plan.room(name)
        if room is None:
            raise not_found("room")
        if not trip.is_going(member.id):
            raise Refusal(409, "Only someone with a place on the trip can be given a bed.", "not_going")
        _refuse_if_too_full(trip, room, group)
        for booking in trip.going:
            if booking.member_id in group:
                plan.placed[booking.member_id] = room.name
                plan.seats[booking.member_id] = Seat(room.name, booking.seats)
        sort_trip(places, trip)
    return member


def keep_together(places: TripPlaces, trip: Trip, body: dict) -> None:
    """These people are never split. Groups sharing a person join; one person alone leaves theirs."""
    _refuse_if_cancelled(trip)
    member_ids = checks.member_ids(body, "member_ids", "people to keep together")
    if not member_ids:
        raise bad_request("Please say who is to stay together.", "member_ids_required")
    for member_id in member_ids:
        _member_named(places.record, member_id)
    plan = trip.cabins
    if len(member_ids) == 1:
        remaining = ([other for other in group if other != member_ids[0]] for group in plan.together)
        plan.together = [group for group in remaining if len(group) > 1]
    else:
        group = list(dict.fromkeys(other for member_id in member_ids for other in plan.group_of(member_id)))
        placed_in = {plan.placed[member_id] for member_id in group if member_id in plan.placed}
        if len(placed_in) > 1:
            raise Refusal(409, "These people have been placed in different rooms. Lift those placements first.",
                          "placed_apart")
        for name in placed_in:
            _refuse_if_too_full(trip, plan.room(name), group)
            for member_id in group:
                if trip.is_going(member_id):
                    plan.placed[member_id] = name
        plan.together = [other for other in plan.together if not set(other) & set(group)] + [group]
    sort_trip(places, trip)


def _refuse_if_too_full(trip: Trip, room: Room, group: list[int]) -> None:
    others = sum(seat.beds for member_id, seat in trip.cabins.seats.items()
                 if seat.room == room.name and member_id not in group)
    needed = sum(booking.seats for booking in trip.going if booking.member_id in group)
    if others + needed > room.beds:
        raise Refusal(409, f"There are not enough free beds in {room.name}.", "room_full")


def _member_named(record: ClubRecord, member_id: object) -> Member:
    if isinstance(member_id, bool) or not isinstance(member_id, int):
        raise bad_request("The member must be given by their member number.", "member_id_bad")
    member = record.member(member_id)
    if member is None or not member.active:
        raise not_found("member")
    return member


# ----- members ----------------------------------------------------------------------------

def ask_to_share(places: TripPlaces, trip: Trip, member: Member, body: dict) -> dict:
    """Save who a member wants to share with and whether they need an accessible room.

    The reply never says whether an address belongs to a member.
    """
    _refuse_if_cancelled(trip)
    if trip.has_started(places.now):
        raise Refusal(409, "This trip has already started, so rooms can no longer be asked for.", "trip_started")
    if "with" not in body and "accessible" not in body:
        raise bad_request("Please say who you would like to share with.", "with_required")
    plan = trip.cabins
    wanted = _addresses(body["with"], member, places.settings.max_bunkmates) if "with" in body else None
    needs_access = checks.yes_or_no(body, "accessible", "accessible choice")
    if wanted is not None:
        plan.requests[member.id] = wanted
    if "accessible" in body:
        plan.accessible = [other for other in plan.accessible if other != member.id]
        if needs_access:
            plan.accessible.append(member.id)
    sort_trip(places, trip)
    if wanted is not None:
        bring_together(places.record, trip, places.settings.cabin_fill, member.id)
    return {"with": plan.requests.get(member.id, []), "accessible": member.id in plan.accessible}


def _addresses(given: object, member: Member, limit: int) -> list[str]:
    if not isinstance(given, list) or any(not isinstance(item, str) or not item.strip() for item in given):
        raise bad_request("Please give the people you would like to share with as a list of email addresses.",
                          "with_bad")
    unique = {same_address(item): item.strip() for item in given}
    unique.pop(same_address(member.email), None)
    if len(unique) > limit:
        raise bad_request(f"You can name at most {limit} people to share with.", "too_many_bunkmates")
    return list(unique.values())


# ----- what each person sees ----------------------------------------------------------------

def view(record: ClubRecord, trip: Trip, viewer: Member) -> dict:
    """Organisers see the whole plan; a member sees only their own room, by short names."""
    plan = trip.cabins
    if not viewer.organiser:
        seat = plan.seats.get(viewer.id)
        if seat is None or trip.cancelled or not trip.is_going(viewer.id):
            return {"room": None, "mates": []}
        return {"room": seat.room, "mates": [{"name": mate.short_name} for mate in _mates(record, trip, viewer.id)]}
    rooms = [{**room.to_dict(), "occupants": []} for room in plan.rooms]
    by_name = {room["name"]: room["occupants"] for room in rooms}
    unplaced = []
    for booking in trip.going:
        member = record.member(booking.member_id)
        seat = plan.seats.get(booking.member_id)
        line = {"member_id": member.id, "name": member.name, "phone": member.phone,
                "guest_name": booking.guest_name, "needs_accessible": member.id in plan.accessible,
                "placed_by_organiser": member.id in plan.placed}
        (by_name[seat.room] if seat else unplaced).append(line)
    return {"rooms": rooms, "unplaced": unplaced, "together": plan.together}


def _mates(record: ClubRecord, trip: Trip, member_id: int) -> list[Member]:
    """The others with a bed in the same room, in sign-up order."""
    seats = trip.cabins.seats
    room = seats[member_id].room
    return [record.member(booking.member_id) for booking in trip.going
            if booking.member_id != member_id and booking.member_id in seats
            and seats[booking.member_id].room == room]


def _refuse_if_cancelled(trip: Trip) -> None:
    if trip.cancelled:
        raise Refusal(409, "This trip has been cancelled, so its rooms cannot be changed.", "trip_cancelled")

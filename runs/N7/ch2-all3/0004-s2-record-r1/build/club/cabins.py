"""Rooms and bunkmates: who sleeps where on a trip.

The organiser sets the rooms, may place people in a room, and may keep people together. Members name
bunkmates (a wish counts only when it is mutual) and say whether they need an accessible room.

`arrange` runs after every change. It seats whoever can be seated, and moves a person only where the
rules say so: a settled plan stays settled. Anyone whose own room changes is mailed; nobody else is.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from . import notices as tell
from .membership import find_member_by_address, same_address
from .notices import Notice
from .plans import CabinPlan, Room
from .records import Booking, ClubRecord, Member, Trip
from .refusals import Refusal, bad_request

NO_ROOM_YET = "no room yet, so the organiser will find you one"
NOBODY_ELSE = "nobody else so far"


@dataclass
class Unit:
    """People who must be seated together: a booking with its guest, and anyone kept with them."""

    members: list[int]
    beds: int
    order: int               # the earliest sign-up in the unit
    accessible: bool
    pin: str | None          # the room the organiser chose for them, if any


def units(trip: Trip) -> list[Unit]:
    """The people going, grouped as they must be seated, in sign-up order."""
    plan = trip.cabins
    bookings = sorted(trip.going, key=lambda booking: booking.order)
    parent = {booking.member_id: booking.member_id for booking in bookings}

    def root(member_id: int) -> int:
        while parent[member_id] != member_id:
            parent[member_id] = parent[parent[member_id]]
            member_id = parent[member_id]
        return member_id

    for group in plan.together:
        present = [member_id for member_id in group if member_id in parent]
        for member_id in present[1:]:
            parent[root(member_id)] = root(present[0])

    grouped: dict[int, list[Booking]] = {}
    for booking in bookings:
        grouped.setdefault(root(booking.member_id), []).append(booking)
    result = []
    for group in grouped.values():
        members = [booking.member_id for booking in group]
        result.append(Unit(
            members=members,
            beds=sum(booking.seats for booking in group),
            order=min(booking.order for booking in group),
            accessible=any(member_id in plan.accessible for member_id in members),
            pin=next((plan.pins[member_id] for member_id in members if member_id in plan.pins), None),
        ))
    return sorted(result, key=lambda unit: unit.order)


class _Seating:
    """Where everyone sits while the arrangement is worked out. `seats` is the plan's own map."""

    def __init__(self, plan: CabinPlan, sizes: dict[int, int], fill: str):
        self.rooms = {room.name: room for room in plan.rooms}
        self.order = [room.name for room in plan.rooms]
        self.seats = plan.seats
        self.sizes = sizes
        self.fill = fill

    def free(self, room: str) -> int:
        used = sum(self.sizes[member_id] for member_id, seat in self.seats.items()
                   if seat == room and member_id in self.sizes)
        return self.rooms[room].beds - used

    def unseat(self, members: list[int]) -> None:
        for member_id in members:
            self.seats.pop(member_id, None)

    def seat(self, members: list[int], room: str) -> None:
        for member_id in members:
            self.seats[member_id] = room

    def snapshot(self) -> dict[int, str]:
        return dict(self.seats)

    def restore(self, snapshot: dict[int, str]) -> None:
        self.seats.clear()
        self.seats.update(snapshot)

    def place(self, unit: Unit, pool: list[str], prefer: list[str]) -> bool:
        """Seat the unit in the first room of `pool` that has beds, preferring the rooms in `prefer`.
        With `in_order` the first room that fits is taken; with `spread` the emptiest one."""
        fitting = [name for name in pool if self.free(name) >= unit.beds]
        if not fitting:
            return False
        room = next((name for name in prefer if name in fitting), None)
        if room is None:
            room = max(fitting, key=self.free) if self.fill == "spread" else fitting[0]
        self.seat(unit.members, room)
        return True


def arrange(trip: Trip, record: ClubRecord, settings, notices: list[Notice]) -> None:
    plan = trip.cabins
    going = {booking.member_id for booking in trip.going}
    room_names = {room.name for room in plan.rooms}
    for member_id in [m for m, seat in plan.seats.items() if m not in going or seat not in room_names]:
        del plan.seats[member_id]
    for member_id in [m for m, room in plan.pins.items() if m not in going or room not in room_names]:
        del plan.pins[member_id]

    # what people were last told: a room that was removed still counts as the room they had
    previous = dict(plan.told)
    seating = _Seating(plan, {booking.member_id: booking.seats for booking in trip.going}, settings.cabin_fill)
    found = units(trip)
    accessible_rooms = [room.name for room in plan.rooms if room.accessible]
    ordinary_rooms = [name for name in seating.order if name not in accessible_rooms]

    # 1. a group sits together: one that is split, or half seated, is taken off and placed again whole
    for unit in found:
        if len({seating.seats.get(member_id) for member_id in unit.members}) > 1:
            seating.unseat(unit.members)

    # 2. a room over its beds lets go of its latest sign-ups, never of anyone the organiser placed
    for room in plan.rooms:
        seated = [unit for unit in found if seating.seats.get(unit.members[0]) == room.name]
        for unit in sorted(seated, key=lambda unit: unit.order, reverse=True):
            if seating.free(room.name) >= 0:
                break
            if unit.pin is None:
                seating.unseat(unit.members)

    # 3. the organiser's placements hold: a pinned unit goes to its room if the beds are there
    for unit in found:
        if unit.pin is None or unit.pin not in room_names:
            continue
        if all(seating.seats.get(member_id) == unit.pin for member_id in unit.members):
            continue
        snapshot = seating.snapshot()
        seating.unseat(unit.members)
        if seating.free(unit.pin) >= unit.beds:
            seating.seat(unit.members, unit.pin)
        else:
            seating.restore(snapshot)

    # 4. people who need an accessible room get one, moving others out of it if the others can be housed
    for unit in found:
        if not unit.accessible or unit.pin is not None or not accessible_rooms:
            continue
        if seating.seats.get(unit.members[0]) in accessible_rooms:
            continue
        snapshot = seating.snapshot()
        seating.unseat(unit.members)
        if seating.place(unit, accessible_rooms, _preferences(unit, previous, plan, record, seating)):
            continue
        seating.restore(snapshot)
        if not _make_room(unit, found, seating, accessible_rooms, ordinary_rooms):
            seating.restore(snapshot)

    # 5. everyone else with no bed gets one, if one fits: an ordinary room first. Someone who needs an
    # accessible room but could not get one above is given an ordinary bed too: nobody goes without.
    # A mutual pair still without beds is seated together where one room can hold both.
    for unit in found:
        if unit.pin is not None or seating.seats.get(unit.members[0]) is not None:
            continue
        prefer = _preferences(unit, previous, plan, record, seating)
        mates = [other for other in _mutual_units(unit, found, plan, record)
                 if other.pin is None and seating.seats.get(other.members[0]) is None]
        if mates:
            together = Unit(members=[m for u in [unit, *mates] for m in u.members],
                            beds=unit.beds + sum(other.beds for other in mates),
                            order=unit.order, accessible=False, pin=None)
            if seating.place(together, ordinary_rooms, prefer):
                continue
        if not seating.place(unit, ordinary_rooms, prefer):
            seating.place(unit, seating.order, prefer)

    # 6. a mutual pair seated apart, and not yet acted on, is brought together if a room has the beds
    _join_new_pairs(found, seating, plan, record, accessible_rooms)

    _tell_changes(trip, record, previous, notices)
    plan.told = {member_id: room for member_id, room in plan.seats.items() if member_id in going}


def _preferences(unit: Unit, previous: dict[int, str], plan: CabinPlan, record: ClubRecord,
                 seating: _Seating) -> list[str]:
    """Rooms to try first: beside a mutual bunkmate, then the room the unit had before."""
    prefer = []
    for member_id in unit.members:
        for partner in mutual_partners(member_id, plan, record):
            if partner in seating.seats:
                prefer.append(seating.seats[partner])
    for member_id in unit.members:
        if member_id in previous:
            prefer.append(previous[member_id])
            break
    return prefer


def _mutual_units(unit: Unit, found: list[Unit], plan: CabinPlan, record: ClubRecord) -> list[Unit]:
    """The other units that this unit has a mutual bunkmate in."""
    wanted: set[int] = set()
    for member_id in unit.members:
        wanted.update(mutual_partners(member_id, plan, record))
    return [other for other in found if other is not unit and wanted & set(other.members)]


def _join_new_pairs(found: list[Unit], seating: _Seating, plan: CabinPlan, record: ClubRecord,
                    accessible_rooms: list[str]) -> None:
    """A mutual pair that is seated in two rooms is brought into one, if a room has the beds for one of
    them. Each pair is acted on once, when it becomes mutual: later drop-outs and sign-ups do not move
    anyone already placed (K8). A pair with someone not yet seated waits until both are seated."""
    unit_of = {member_id: unit for unit in found for member_id in unit.members}
    acted_on = {tuple(pair) for pair in plan.mutual_checked}
    kept: list[list[int]] = []
    for member_id in sorted(unit_of):
        for partner in sorted(mutual_partners(member_id, plan, record)):
            if partner not in unit_of or partner < member_id:
                continue
            pair = (member_id, partner)
            if pair in acted_on:
                kept.append(list(pair))
                continue
            ra, rb = seating.seats.get(member_id), seating.seats.get(partner)
            if ra is None or rb is None:
                continue
            kept.append(list(pair))
            unit_a, unit_b = unit_of[member_id], unit_of[partner]
            if ra == rb or unit_a is unit_b:
                continue
            _join(unit_a, unit_b, seating, accessible_rooms)
    plan.mutual_checked = kept


def _join(unit_a: Unit, unit_b: Unit, seating: _Seating, accessible_rooms: list[str]) -> None:
    """Put two seated units into one ordinary room. The later sign-up moves to the other's room if it has
    the beds; failing that, both move to a room that has the beds for them both. Otherwise nothing moves."""
    ra, rb = seating.seats[unit_a.members[0]], seating.seats[unit_b.members[0]]
    movable = [unit for unit in (unit_a, unit_b) if unit.pin is None and not unit.accessible]
    for mover, target in sorted([(unit_b, ra), (unit_a, rb)], key=lambda item: -item[0].order):
        if mover not in movable or target in accessible_rooms or seating.free(target) < mover.beds:
            continue
        seating.unseat(mover.members)
        seating.seat(mover.members, target)
        return
    if len(movable) < 2:
        return
    needed = unit_a.beds + unit_b.beds
    for target in seating.order:
        if target in accessible_rooms or target in (ra, rb) or seating.free(target) < needed:
            continue
        seating.unseat(unit_a.members + unit_b.members)
        seating.seat(unit_a.members + unit_b.members, target)
        return


def _make_room(unit: Unit, found: list[Unit], seating: _Seating, accessible_rooms: list[str],
               ordinary_rooms: list[str]) -> bool:
    """Free beds in an accessible room for `unit` by moving ordinary people out, each to a bed elsewhere
    (an ordinary room first, then any other accessible room with space). If that cannot be done for
    any room, nothing changes."""
    start = seating.snapshot()
    for room in accessible_rooms:
        seating.unseat(unit.members)
        needed = unit.beds - seating.free(room)
        if needed > 0:
            victims = [other for other in found
                       if other is not unit and other.pin is None and not other.accessible
                       and seating.seats.get(other.members[0]) == room]
            freed = 0
            elsewhere = ordinary_rooms + [name for name in accessible_rooms if name != room]
            for victim in sorted(victims, key=lambda other: other.order, reverse=True):
                if freed >= needed:
                    break
                seating.unseat(victim.members)
                if seating.place(victim, elsewhere, []):
                    freed += victim.beds
                else:
                    seating.seat(victim.members, room)
            if freed < needed:
                seating.restore(start)
                continue
        seating.seat(unit.members, room)
        return True
    seating.restore(start)
    return False


def mutual_partners(member_id: int, plan: CabinPlan, record: ClubRecord) -> list[int]:
    """Members who named this member's address, and whom this member named too."""
    me = record.member(member_id)
    if me is None:
        return []
    mine = same_address(me.email)
    partners = []
    for address in plan.requests.get(member_id, []):
        other = find_member_by_address(record, address)
        if other is not None and other.id != member_id and mine in plan.requests.get(other.id, []):
            partners.append(other.id)
    return partners


def _tell_changes(trip: Trip, record: ClubRecord, previous: dict[int, str], notices: list[Notice]) -> None:
    plan = trip.cabins
    going = {booking.member_id for booking in trip.going}
    for member_id in sorted(set(previous) | set(plan.seats)):
        if member_id not in going:
            continue
        old, new = previous.get(member_id), plan.seats.get(member_id)
        if old == new:
            continue
        if new is None:
            notices.append(Notice(kind=tell.ROOM_MOVED, member_id=member_id, trip_id=trip.id,
                                  details={"room": NO_ROOM_YET, "previous_room": old, "mates": NOBODY_ELSE}))
        elif old is None:
            notices.append(Notice(kind=tell.ROOM_PLACED, member_id=member_id, trip_id=trip.id,
                                  details={"room": new, "mates": _mates(trip, record, member_id, new)}))
        else:
            notices.append(Notice(kind=tell.ROOM_MOVED, member_id=member_id, trip_id=trip.id,
                                  details={"room": new, "previous_room": old,
                                           "mates": _mates(trip, record, member_id, new)}))


def _mates(trip: Trip, record: ClubRecord, member_id: int, room: str) -> str:
    names = []
    for booking in sorted(trip.going, key=lambda item: item.order):
        if booking.member_id == member_id or trip.cabins.seats.get(booking.member_id) != room:
            continue
        member = record.member(booking.member_id)
        if member is not None:
            names.append(member.short_name)
    return ", ".join(names) or NOBODY_ELSE


# ----- the organiser's and members' calls ---------------------------------------------------------

def parse_rooms(body: dict) -> list[Room]:
    """The rooms sent: each with a unique name, a number of beds, and whether it is accessible."""
    raw = body.get("rooms")
    if not isinstance(raw, list):
        raise bad_request("Please give the rooms as a list, each with a name and a number of beds.", "rooms_bad")
    rooms: list[Room] = []
    names: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            raise bad_request("Each room must be given with a name and a number of beds.", "room_bad")
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise bad_request("Each room needs a name.", "room_name_required")
        name = name.strip()
        if name in names:
            raise bad_request(f"There are two rooms called {name}. Room names must be unique.", "room_name_taken")
        beds = item.get("beds")
        if isinstance(beds, bool) or not isinstance(beds, int) or beds < 1:
            raise bad_request(f"Room {name} needs a whole number of beds, at least 1.", "room_beds_bad")
        accessible = item.get("accessible", False)
        if not isinstance(accessible, bool):
            raise bad_request(f"Room {name} must say whether it is accessible, true or false.", "room_access_bad")
        names.add(name)
        rooms.append(Room(name, beds, accessible))
    return rooms


def refuse_unless_open(trip: Trip, now: datetime) -> None:
    """Rooms, places and bunkmates are only arranged while the trip is open: a change after it has
    started or been cancelled would be kept and never applied, so it is refused instead."""
    if trip.cancelled:
        raise Refusal(409, "This trip has been cancelled, so its rooms and bunkmates cannot be changed.",
                      "trip_cancelled")
    if trip.has_started(now):
        raise Refusal(409, "This trip has started, so its rooms and bunkmates cannot be changed now.",
                      "trip_started")


def replace_rooms(trip: Trip, rooms: list[Room]) -> None:
    plan = trip.cabins
    placed: dict[str, int] = {}
    for booking in trip.going:
        room = plan.pins.get(booking.member_id)
        if room is not None:
            placed[room] = placed.get(room, 0) + booking.seats
    for room in rooms:
        if placed.get(room.name, 0) > room.beds:
            raise Refusal(409, f"{placed[room.name]} people are placed in {room.name}, so it cannot be cut to "
                               f"{room.beds} bed(s). Lift some of those placements first, so nothing has changed.",
                          "room_over_placed")
    plan.rooms = rooms


def guest_added(trip: Trip, member_id: int) -> None:
    """A booking that has just grown (a guest was added) gives up its bed if its room cannot hold it now.
    Arrangement then seats it elsewhere if a room has two beds free; a placed booking stays unplaced.
    Nobody else is moved."""
    plan = trip.cabins
    room_name = plan.seats.get(member_id)
    unit = next((unit for unit in units(trip) if member_id in unit.members), None)
    room = next((room for room in plan.rooms if room.name == room_name), None)
    if unit is None or room is None:
        return
    used = sum(booking.seats for booking in trip.going
               if plan.seats.get(booking.member_id) == room_name and booking.member_id not in unit.members)
    if room.beds - used >= unit.beds:
        return
    for member in unit.members:
        plan.seats.pop(member, None)


def set_bunkmates(trip: Trip, record: ClubRecord, member: Member, body: dict, max_bunkmates: int) -> None:
    """A member names the addresses they would like to share with, and whether they need an accessible room.
    A new list replaces the old one. Unknown addresses are kept and simply do nothing."""
    if trip.booking_of(member.id) is None:
        raise Refusal(409, "You are not on this trip, so there are no bunkmates to ask for.", "not_on_trip")
    plan = trip.cabins
    wanted = None
    if "with" in body:
        addresses = body["with"]
        if not isinstance(addresses, list) or any(not isinstance(a, str) for a in addresses):
            raise bad_request("Please give the bunkmates as a list of email addresses.", "with_bad")
        wanted = [a for a in dict.fromkeys(same_address(a) for a in addresses if a.strip())
                  if a != same_address(member.email)]
        if len(wanted) > max_bunkmates:
            raise bad_request(f"You can name up to {max_bunkmates} bunkmates.", "too_many_bunkmates")
    flag = None
    if "accessible" in body:
        flag = body["accessible"]
        if not isinstance(flag, bool):
            raise bad_request("Please say whether you need an accessible room, true or false.", "accessible_bad")
    if wanted is not None:
        if wanted:
            plan.requests[member.id] = wanted
        else:
            plan.requests.pop(member.id, None)
    if flag is True and member.id not in plan.accessible:
        plan.accessible.append(member.id)
    elif flag is False and member.id in plan.accessible:
        plan.accessible.remove(member.id)


def place(trip: Trip, record: ClubRecord, member_id: int, room_name: str | None) -> None:
    """The organiser puts someone in a room (they keep to it through every later arrangement), or
    lifts the placement with None. Someone in a group takes the whole group with them."""
    plan = trip.cabins
    unit = next((unit for unit in units(trip) if member_id in unit.members), None)
    members = unit.members if unit is not None else [member_id]
    if room_name is None:
        for member in members:
            plan.pins.pop(member, None)
        return
    room = next((room for room in plan.rooms if room.name == room_name), None)
    if room is None:
        raise bad_request(f"There is no room called {room_name} on this trip.", "room_unknown")
    if unit is None:
        raise Refusal(409, "Only someone going on the trip can be given a bed.", "not_going")
    used = sum(booking.seats for booking in trip.going
               if plan.seats.get(booking.member_id) == room_name and booking.member_id not in unit.members)
    if room.beds - used < unit.beds:
        raise Refusal(409, f"Room {room_name} does not have {unit.beds} free bed(s) for them, "
                           "so nothing has changed.", "room_full")
    for member in members:
        plan.pins[member] = room_name


def keep_together(trip: Trip, record: ClubRecord, member_ids: list[int]) -> None:
    """Merge these people into one group that is never split. Groups that share someone are joined."""
    plan = trip.cabins
    if len(set(member_ids)) < 2:
        raise bad_request("Please name at least two people to keep together.", "together_too_few")
    for member_id in member_ids:
        member = record.member(member_id)
        if member is None or not member.active or trip.booking_of(member_id) is None:
            raise bad_request("Everyone kept together must be on this trip.", "together_not_on_trip")
    merged = set(member_ids)
    kept = []
    for group in plan.together:
        if merged & set(group):
            merged |= set(group)
        else:
            kept.append(group)
    pins = {plan.pins[member_id] for member_id in merged if member_id in plan.pins}
    if len(pins) > 1:
        raise Refusal(409, "These people are placed in different rooms, so they cannot be kept together "
                           "until one of those placements is lifted.", "pins_differ")
    if pins:
        # a placed person's room must take the whole group, or the grouping is refused and nothing changes
        room_name = next(iter(pins))
        room = next((room for room in plan.rooms if room.name == room_name), None)
        group_seats = sum(booking.seats for booking in trip.going if booking.member_id in merged)
        used = sum(booking.seats for booking in trip.going
                   if plan.seats.get(booking.member_id) == room_name and booking.member_id not in merged)
        if room is None or room.beds - used < group_seats:
            raise Refusal(409, f"Room {room_name} does not have {group_seats} free bed(s) for all of them, "
                               "so nothing has changed.", "group_does_not_fit")
    kept.append(sorted(merged))
    plan.together = kept


def apart(trip: Trip, member_id: int) -> None:
    """Take someone out of their group. A group of one is no group."""
    plan = trip.cabins
    kept = []
    for group in plan.together:
        remaining = [member for member in group if member != member_id]
        if len(remaining) >= 2:
            kept.append(remaining)
    plan.together = kept


def organiser_view(trip: Trip, record: ClubRecord) -> dict:
    plan = trip.cabins
    bookings = sorted(trip.going, key=lambda booking: booking.order)
    rooms = []
    for room in plan.rooms:
        occupants = [_person(record, booking) for booking in bookings
                     if plan.seats.get(booking.member_id) == room.name]
        rooms.append({"name": room.name, "beds": room.beds, "accessible": room.accessible,
                      "occupants": occupants})
    unplaced = [_person(record, booking) for booking in bookings
                if booking.member_id not in plan.seats]
    accessible_rooms = {room.name for room in plan.rooms if room.accessible}
    # people who need an accessible room and do not have one (unplaced, or in an ordinary room)
    unmet = [_person(record, booking) for booking in bookings
             if booking.member_id in plan.accessible and plan.seats.get(booking.member_id) not in accessible_rooms]
    return {"rooms": rooms, "unplaced": unplaced, "unmet_accessible": unmet}


def member_view(trip: Trip, record: ClubRecord, viewer: Member) -> dict:
    plan = trip.cabins
    room = plan.seats.get(viewer.id) if trip.is_going(viewer.id) else None
    if room is None:
        return {"room": None, "mates": []}
    mates = []
    for booking in sorted(trip.going, key=lambda item: item.order):
        if booking.member_id == viewer.id or plan.seats.get(booking.member_id) != room:
            continue
        member = record.member(booking.member_id)
        if member is not None:
            mates.append({"name": member.short_name})
    return {"room": room, "mates": mates}


def _person(record: ClubRecord, booking: Booking) -> dict:
    member = record.member(booking.member_id)
    return {"member_id": booking.member_id, "name": member.name if member else "Former member",
            "phone": member.phone if member else "", "guest_name": booking.guest_name}

"""Rooms and bunkmates: who sleeps where on a trip.

The organiser sets the rooms, may place people in a room, and may keep people together. Members name
bunkmates (a wish counts only when it is mutual) and say whether they need an accessible room.

`arrange` runs after every change. It seats whoever can be seated, and moves a person only where the
rules say so: a settled plan stays settled. Anyone whose own room changes is mailed; nobody else is.
"""

from __future__ import annotations

from dataclasses import dataclass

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
    previous = dict(plan.seats)  # before anything is taken away, so every lost or moved bed is told
    for member_id in [m for m, seat in plan.seats.items() if m not in going or seat not in room_names]:
        del plan.seats[member_id]
    for member_id in [m for m, room in plan.pins.items() if m not in going or room not in room_names]:
        del plan.pins[member_id]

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
            # the room cannot take the whole group any more: the placement is let go, and the group is
            # seated elsewhere (step 5), rather than left with no bed at all
            seating.restore(snapshot)
            for member_id in unit.members:
                plan.pins.pop(member_id, None)
            unit.pin = None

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

    # 5. everyone with no bed gets one, if one fits: an ordinary room first (someone who needs an
    # accessible room and cannot have one still gets a bed, and is told by the room mail)
    for unit in found:
        if unit.pin is not None or seating.seats.get(unit.members[0]) is not None:
            continue
        prefer = _preferences(unit, previous, plan, record, seating)
        if not seating.place(unit, ordinary_rooms, prefer):
            seating.place(unit, seating.order, prefer)

    # 6. a mutual wish is granted: two people who named each other share a room, by a move or a swap
    _share_mutual_wishes(found, record, plan, seating, accessible_rooms)

    _tell_changes(trip, record, previous, notices)


def _share_mutual_wishes(found: list[Unit], record: ClubRecord, plan: CabinPlan, seating: _Seating,
                         accessible_rooms: list[str]) -> None:
    """Where two people who named each other are in different rooms, move one into the other's room,
    or swap places with someone there. Organiser placements are never moved; nothing changes if
    neither move fits."""
    unit_of = {member_id: unit for unit in found for member_id in unit.members}
    for unit in found:
        if unit.pin is not None:
            continue
        for member_id in unit.members:
            for partner in mutual_partners(member_id, plan, record):
                if partner not in unit_of or unit_of[partner] is unit:
                    continue
                target = seating.seats.get(partner)
                if target is None or seating.seats.get(member_id) == target:
                    continue
                _move_or_swap(unit, target, found, seating, accessible_rooms)


def _move_or_swap(unit: Unit, room: str, found: list[Unit], seating: _Seating,
                  accessible_rooms: list[str]) -> bool:
    """Put `unit` into `room`: into free beds, or in exchange for an unpinned unit there who takes its beds."""
    if (room in accessible_rooms) != unit.accessible:
        return False
    here = seating.seats.get(unit.members[0])
    start = seating.snapshot()
    seating.unseat(unit.members)
    if seating.free(room) >= unit.beds:
        seating.seat(unit.members, room)
        return True
    if here is None:
        seating.restore(start)
        return False
    for other in found:
        if other is unit or other.pin is not None or seating.seats.get(other.members[0]) != room:
            continue
        if (here in accessible_rooms) != other.accessible:
            continue
        seating.unseat(other.members)
        if seating.free(room) >= unit.beds and seating.free(here) >= other.beds:
            seating.seat(unit.members, room)
            seating.seat(other.members, here)
            return True
        seating.restore(start)
        seating.unseat(unit.members)
    seating.restore(start)
    return False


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


def _make_room(unit: Unit, found: list[Unit], seating: _Seating, accessible_rooms: list[str],
               ordinary_rooms: list[str]) -> bool:
    """Free beds in an accessible room for `unit` by moving ordinary people out, each to a bed elsewhere.
    If that cannot be done for any room, nothing changes."""
    start = seating.snapshot()
    for room in accessible_rooms:
        seating.unseat(unit.members)
        needed = unit.beds - seating.free(room)
        if needed > 0:
            victims = [other for other in found
                       if other is not unit and other.pin is None and not other.accessible
                       and seating.seats.get(other.members[0]) == room]
            freed = 0
            for victim in sorted(victims, key=lambda other: other.order, reverse=True):
                if freed >= needed:
                    break
                seating.unseat(victim.members)
                if seating.place(victim, ordinary_rooms, []):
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
    return ", ".join(entry["name"] for entry in _room_mates(trip, record, member_id, room)) or NOBODY_ELSE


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


def replace_rooms(trip: Trip, rooms: list[Room]) -> None:
    trip.cabins.rooms = rooms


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
    return {"rooms": rooms, "unplaced": unplaced}


def member_view(trip: Trip, record: ClubRecord, viewer: Member) -> dict:
    plan = trip.cabins
    room = plan.seats.get(viewer.id) if trip.is_going(viewer.id) else None
    if room is None:
        return {"room": None, "mates": []}
    return {"room": room, "mates": _room_mates(trip, record, viewer.id, room)}


def _room_mates(trip: Trip, record: ClubRecord, viewer_id: int, room: str) -> list[dict]:
    """The others in the room, by short name; a guest is listed too, after the member who brought them."""
    mates = []
    for booking in sorted(trip.going, key=lambda item: item.order):
        if trip.cabins.seats.get(booking.member_id) != room:
            continue
        member = record.member(booking.member_id)
        if booking.member_id != viewer_id and member is not None:
            mates.append({"name": member.short_name})
        if booking.guest_name:
            if booking.member_id == viewer_id:
                label = "your guest"
            elif member is not None:
                label = f"guest of {member.short_name}"
            else:
                label = "guest"
            mates.append({"name": f"{_short_text(booking.guest_name)} ({label})"})
    return mates


def _short_text(full: str) -> str:
    """'Sam Jones' for the guest's short name: first name and an initial, as for members."""
    words = full.split()
    if len(words) < 2:
        return full.strip()
    return f"{words[0]} {words[-1][0]}."


def check_room_plan(trip: Trip, rooms: list[Room]) -> None:
    """Refuse a new room plan that would leave a room with more placed people than beds."""
    plan = trip.cabins
    sizes = {booking.member_id: booking.seats for booking in trip.going}
    for room in rooms:
        placed = sum(sizes[member_id] for member_id, name in plan.pins.items()
                     if name == room.name and member_id in sizes)
        if placed > room.beds:
            raise Refusal(409, f"Room {room.name} would have {placed} people placed in it but only "
                               f"{room.beds} bed(s), so nothing has changed.", "room_over_beds")


def no_bed_for_guest(trip: Trip, member_id: int) -> bool:
    """True when a placed member's room has no second bed for a guest they would bring."""
    plan = trip.cabins
    room_name = plan.pins.get(member_id) or plan.seats.get(member_id)
    room = next((room for room in plan.rooms if room.name == room_name), None)
    if room is None or member_id not in plan.seats:
        return False
    used = sum(booking.seats for booking in trip.going
               if booking.member_id != member_id and plan.seats.get(booking.member_id) == room_name)
    return room.beds - used < 2


def _person(record: ClubRecord, booking: Booking) -> dict:
    member = record.member(booking.member_id)
    return {"member_id": booking.member_id, "name": member.name if member else "Former member",
            "phone": member.phone if member else "", "guest_name": booking.guest_name}

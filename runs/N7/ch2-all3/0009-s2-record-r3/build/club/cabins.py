"""Rooms and bunkmates: who sleeps where on a trip with a hut.

- Only organisers set the rooms, pin people to a room and keep people together (KD1).
- A member names the people they would like to share with. A name counts only when it is mutual:
  A names B and B names A (K1). Unknown addresses are kept and do nothing (K6).
- `keep_plan` works out the beds after every change to the trip. A person who has a bed keeps it
  (K8) unless an organiser's pin (K7), an accessible need (K9) or a group that must not be split (K12)
  moves them. Someone who needs an accessible room is put in one, moving a person who does not need
  it to a plain room with a free bed if that is the only way; nobody is left without a bed to make
  room (K9). Anyone who does not need an accessible room is seated by the fill setting (K4) in any room
  with beds free, accessible or not; an accessible room is cleared for someone who needs one (K9).
- Everyone with a bed, or who loses one, is mailed when their own room changes, and never otherwise.
  `Trip.room_told` keeps the room each person was last told, so a restart or an import mails no one
  twice (K13, K10).
- A member sees only their own room, and the others in it by short name. Waiting people see no room.
  The organiser sees everyone, with phone numbers (K11).
"""

from __future__ import annotations

from dataclasses import dataclass

from . import checks
from . import notices as tell
from .notices import Notice
from .records import Booking, ClubRecord, Member, Room, Trip
from .refusals import Refusal, bad_request, not_found

NOBODY_ELSE = "nobody else yet"


@dataclass
class _Unit:
    """People who must share a room: a group of going members, or one booking, with any guest."""

    bookings: list[Booking]
    pin: str | None
    accessible: bool

    @property
    def members(self) -> list[int]:
        return [booking.member_id for booking in self.bookings]

    @property
    def seats(self) -> int:
        return sum(booking.seats for booking in self.bookings)

    @property
    def order(self) -> int:
        return min(booking.seq for booking in self.bookings)


# ----- the organiser's and members' calls ----------------------------------------------------------


def set_rooms(trip: Trip, body: dict) -> None:
    """`PUT .../rooms`: the trip's rooms become the list sent."""
    listed = body.get("rooms")
    if not isinstance(listed, list):
        raise bad_request("Please give the rooms as a list, each with a name and a number of beds.", "rooms_bad")
    rooms: list[Room] = []
    names: set[str] = set()
    for item in listed:
        if not isinstance(item, dict):
            raise bad_request("Each room needs a name and a number of beds.", "room_bad")
        name = checks.text(item, "name", "room name")
        if not name:
            raise bad_request("Please give every room a name.", "room_name_required")
        if name.casefold() in names:
            raise bad_request(f"There is more than one room called {name}.", "room_name_taken")
        beds = checks.whole_number(item, "beds", "number of beds")
        if beds < 1:
            raise bad_request(f"The room {name} needs at least one bed.", "beds_bad")
        names.add(name.casefold())
        rooms.append(Room(name, beds, checks.yes_or_no(item, "accessible", "accessible choice")))
    trip.rooms = rooms


def ask_for_bunkmates(trip: Trip, member: Member, body: dict, max_bunkmates: int) -> dict:
    """`POST .../bunkmates`: who I would like to share with, and whether I need an accessible room.

    The reply is the same whether or not an address belongs to a member (K6)."""
    if "with" not in body and "accessible" not in body:
        raise bad_request("Please say who you would like to share with, or whether you need an accessible room.",
                          "bunkmates_required")
    # check the whole body before changing anything, so a refused call leaves the old choices in place
    emails = _addresses(body["with"], member, max_bunkmates) if "with" in body else None
    need = checks.yes_or_no(body, "accessible", "accessible choice") if "accessible" in body else None
    reply: dict = {}
    if emails is not None:
        if emails:
            trip.bunk_requests[member.id] = emails
        else:
            trip.bunk_requests.pop(member.id, None)  # an empty list clears the earlier one (KD2)
        reply["with"] = emails
    if need is not None:
        if need and member.id not in trip.needs_access:
            trip.needs_access.append(member.id)
        if not need and member.id in trip.needs_access:
            trip.needs_access.remove(member.id)
        reply["accessible"] = need
    return reply


def pin(trip: Trip, body: dict) -> None:
    """`POST .../cabins/place`: put someone in a room, or lift it with a null room (K7, K12).

    A pinned person takes their whole group with them if they fit, and is otherwise refused with
    nothing changed. A full room is refused with 409."""
    member_id = checks.member_number(body, "member_id", "member number")
    if "room" not in body:
        raise bad_request("Please say which room, or null to lift the placement.", "room_required")
    room = body["room"]
    if room is not None and not isinstance(room, str):
        raise bad_request("The room must be written as its name.", "room_not_text")
    if not trip.is_going(member_id):
        raise Refusal(409, "Only someone going on the trip can be given a bed.", "not_going")
    unit = _unit_of(trip, member_id)
    if room is None:
        for member in unit.members:
            trip.pins.pop(member, None)
        return
    target = _room_named(trip, room)
    others = sum(booking.seats for booking in trip.going
                 if trip.beds.get(booking.member_id) == target.name and booking.member_id not in unit.members)
    if unit.seats > target.beds - others:
        if len(unit.members) > 1:
            raise Refusal(409, "There are not enough beds in that room for the whole group, so nothing has changed.",
                          "room_full")
        raise Refusal(409, "That room is full, so nothing has changed.", "room_full")
    for member in unit.members:
        trip.pins[member] = target.name


def keep_together(trip: Trip, record: ClubRecord, body: dict) -> None:
    """`POST .../cabins/together`: these people are never split (K12). `"apart": true` undoes it."""
    ids = checks.member_ids(body, "member_ids", "people to keep together")
    if ids is None:
        raise bad_request("Please give the people to keep together as a list of member numbers.", "member_ids_required")
    if checks.yes_or_no(body, "apart", "apart choice"):
        trip.groups = [[member for member in group if member not in ids] for group in trip.groups]
        trip.groups = [group for group in trip.groups if len(group) >= 2]
        return
    if len(ids) < 2:
        raise bad_request("Please name at least two people to keep together.", "not_enough_people")
    for member_id in ids:
        member = record.member(member_id)
        if member is None or not member.active:
            raise not_found("member")
    merged = set(ids)
    kept = []
    for group in trip.groups:
        if merged & set(group):
            merged |= set(group)
        else:
            kept.append(group)
    pinned = {trip.pins[member] for member in merged if member in trip.pins}
    if len(pinned) > 1:
        raise Refusal(409, "Some of them are pinned to different rooms, so they cannot be kept together.",
                      "pins_clash")
    for name in pinned:
        room = next((room for room in trip.rooms if room.name == name), None)
        if room is None:
            continue
        needed = sum(booking.seats for booking in trip.going if booking.member_id in merged)
        held = sum(booking.seats for booking in trip.going
                   if booking.member_id not in merged and trip.pins.get(booking.member_id) == name)
        if needed > room.beds - held:
            raise Refusal(409, f"{name} does not have beds for all of them, so they cannot be kept together "
                               "there, and nothing has changed.", "room_full")
    trip.groups = kept + [sorted(merged)]


def organiser_view(trip: Trip, record: ClubRecord) -> dict:
    going = _by_order(trip.going)
    rooms = []
    for room in trip.rooms:
        here = [booking for booking in going if trip.beds.get(booking.member_id) == room.name]
        rooms.append({
            "name": room.name, "beds": room.beds, "accessible": room.accessible,
            "free": room.beds - sum(booking.seats for booking in here),
            "occupants": [_occupant(trip, record, booking) for booking in here],
        })
    unplaced = [_occupant(trip, record, booking) for booking in going if booking.member_id not in trip.beds]
    return {"rooms": rooms, "unplaced": unplaced}


def member_view(trip: Trip, record: ClubRecord, viewer_id: int) -> dict:
    room = trip.beds.get(viewer_id) if trip.is_going(viewer_id) else None
    if room is None:
        return {"room": None, "mates": []}
    mates = [{"name": _short(record, booking.member_id)} for booking in _by_order(trip.going)
             if booking.member_id != viewer_id and trip.beds.get(booking.member_id) == room]
    return {"room": room, "mates": mates}


# ----- keeping the plan up to date ------------------------------------------------------------------


def keep_plan(places, trip: Trip) -> None:
    """Called at every step of the club's work: settle the beds of a trip that is still open."""
    if trip.is_open(places.now):
        settle(trip, places.record, places.notices, places.settings.cabin_fill)


def settle(trip: Trip, record: ClubRecord, notices: list[Notice], fill: str) -> None:
    rooms = {room.name: room for room in trip.rooms}
    going = {booking.member_id for booking in trip.going}
    previous = {member: room for member, room in trip.beds.items() if member in going and room in rooms}
    trip.pins = {member: room for member, room in trip.pins.items() if member in going and room in rooms}
    units = _units(trip)
    plan = _Plan(rooms, units, fill)
    _place_pinned(plan)
    _keep_settled(plan, previous, trip.seats_seated)
    _seat_accessible(plan)
    _seat_the_rest(plan, _mutual_partners(trip, record))
    assignment: dict[int, str] = {}
    for index, unit in enumerate(units):
        room = plan.placed.get(index)
        if room is not None:
            for member in unit.members:
                assignment[member] = room
    trip.beds = assignment
    trip.seats_seated = {booking.member_id: booking.seats for booking in trip.going}
    _tell_of_rooms(trip, record, notices, assignment)


class _Plan:
    """The beds handed out so far in one settling: which unit is in which room, and how full each room is."""

    def __init__(self, rooms: dict[str, Room], units: list[_Unit], fill: str):
        self.rooms = rooms
        self.units = units
        self.fill = fill
        self.placed: dict[int, str] = {}
        self.occupied = {name: 0 for name in rooms}

    def free(self, room: str) -> int:
        return self.rooms[room].beds - self.occupied[room]

    def fits(self, room: str, unit: _Unit) -> bool:
        return self.free(room) >= unit.seats

    def put(self, index: int, room: str) -> None:
        self.placed[index] = room
        self.occupied[room] += self.units[index].seats

    def lift(self, index: int) -> None:
        room = self.placed.pop(index)
        self.occupied[room] -= self.units[index].seats

    def choose(self, options: list[str]) -> str:
        """Where to put someone among rooms that all have room: the first, or the emptiest (K4)."""
        if self.fill == "spread":
            return max(options, key=self.free)
        return options[0]

    def room_names(self, accessible: bool) -> list[str]:
        return [name for name, room in self.rooms.items() if room.accessible == accessible]

    def snapshot(self) -> tuple[dict[int, str], dict[str, int]]:
        return dict(self.placed), dict(self.occupied)

    def restore(self, saved: tuple[dict[int, str], dict[str, int]]) -> None:
        self.placed, self.occupied = saved


def _place_pinned(plan: _Plan) -> None:
    """An organiser's placement beats every rule and every request (K7)."""
    for index, unit in enumerate(plan.units):
        if unit.pin is not None and plan.fits(unit.pin, unit):
            plan.put(index, unit.pin)


def _keep_settled(plan: _Plan, previous: dict[int, str], seats_before: dict[int, int]) -> None:
    """Whoever already has a bed keeps it, if their room still has the beds and suits them (K8).

    Bookings that have not changed since the last settling are seated first, so a booking that has
    grown (a guest added) cannot take the bed of someone already placed (K8, K14)."""
    grown = {index: any(seats_before.get(booking.member_id) != booking.seats for booking in unit.bookings)
             for index, unit in enumerate(plan.units)}
    for index in sorted(range(len(plan.units)), key=lambda index: grown[index]):  # stable: sign-up order within
        unit = plan.units[index]
        if index in plan.placed:
            continue
        homes = {previous[member] for member in unit.members if member in previous}
        if len(homes) != 1:
            continue
        home = homes.pop()
        if plan.fits(home, unit) and (plan.rooms[home].accessible or not unit.accessible):
            plan.put(index, home)


def _seat_accessible(plan: _Plan) -> None:
    """Someone who needs no stairs takes an accessible room (K9)."""
    accessible_rooms = plan.room_names(True)
    for index, unit in enumerate(plan.units):
        if index in plan.placed or not unit.accessible:
            continue
        options = [room for room in accessible_rooms if plan.fits(room, unit)]
        if options:
            plan.put(index, plan.choose(options))
            continue
        for room in accessible_rooms:
            if _clear_beds_for(plan, room, unit):
                plan.put(index, room)
                break


def _clear_beds_for(plan: _Plan, room: str, unit: _Unit) -> bool:
    """Move people who do not need an accessible room out of `room`, to plain rooms with a free bed.

    Nothing moves unless the unit then fits; if it cannot be made to fit, nothing is changed."""
    if plan.fits(room, unit):
        return True
    saved = plan.snapshot()
    movers = sorted(
        (index for index, placed_in in plan.placed.items()
         if placed_in == room and not plan.units[index].accessible and plan.units[index].pin is None),
        key=lambda index: -plan.units[index].order,  # the latest arrivals move first
    )
    plain_rooms = plan.room_names(False)
    for index in movers:
        if plan.fits(room, unit):
            break
        targets = [other for other in plain_rooms if plan.fits(other, plan.units[index])]
        if targets:
            plan.lift(index)
            plan.put(index, plan.choose(targets))
    if plan.fits(room, unit):
        return True
    plan.restore(saved)
    return False


def _seat_the_rest(plan: _Plan, partners: dict[int, set[int]]) -> None:
    """Everyone else, in sign-up order: beside a mutual bunkmate if possible (K1), else by the fill setting (K4).

    Mutual bunkmates who are both still without a bed go into one room that holds them both (K1),
    before anyone else can take the beds between them."""
    index_of = {member: index for index, unit in enumerate(plan.units) for member in unit.members}
    for index, unit in enumerate(plan.units):
        if index in plan.placed or unit.accessible:
            continue
        room = _partners_room(plan, unit, partners, index_of)
        if room is not None:
            plan.put(index, room)
            continue
        pair = _room_for_pair(plan, index, partners, index_of)
        if pair is not None:
            room, other = pair
            plan.put(index, room)
            plan.put(other, room)
            continue
        options = [name for name in plan.rooms if plan.fits(name, unit)]
        if options:
            plan.put(index, plan.choose(options))


def _room_for_pair(plan: _Plan, index: int, partners: dict[int, set[int]],
                   index_of: dict[int, int]) -> tuple[str, int] | None:
    """A room with beds for this unit and an unplaced mutual bunkmate's unit together: (room, that unit's index)."""
    unit = plan.units[index]
    for member in unit.members:
        for other in sorted(partners.get(member, ())):
            other_index = index_of.get(other)
            if other_index is None or other_index == index or other_index in plan.placed:
                continue
            partner = plan.units[other_index]
            if partner.accessible:
                continue
            options = [name for name in plan.rooms if plan.free(name) >= unit.seats + partner.seats]
            if options:
                return plan.choose(options), other_index
    return None


def _partners_room(plan: _Plan, unit: _Unit, partners: dict[int, set[int]], index_of: dict[int, int]) -> str | None:
    for member in unit.members:
        for other in sorted(partners.get(member, ())):
            index = index_of.get(other)
            if index is None or index not in plan.placed:
                continue
            room = plan.placed[index]
            if plan.fits(room, unit):
                return room
    return None


def _tell_of_rooms(trip: Trip, record: ClubRecord, notices: list[Notice], assignment: dict[int, str]) -> None:
    """Mail people whose own room changed since they were last told; nobody else."""
    going = {booking.member_id for booking in trip.going}
    for member in list(trip.room_told):
        if member not in going:
            trip.room_told.pop(member)  # left the trip: they chose that, so no mail
    for booking in _by_order(trip.going):
        member = booking.member_id
        now_in = assignment.get(member)
        was_in = trip.room_told.get(member)
        if now_in == was_in:
            continue
        if now_in is not None:
            notices.append(Notice(tell.ROOM, member, trip.id,
                                  {"room": now_in, "mates": _mates_text(trip, record, assignment, member, now_in)}))
            trip.room_told[member] = now_in
        else:
            notices.append(Notice(tell.ROOM_GONE, member, trip.id, {"room": was_in}))
            trip.room_told.pop(member, None)


def _mates_text(trip: Trip, record: ClubRecord, assignment: dict[int, str], member: int, room: str) -> str:
    names = [_short(record, booking.member_id) for booking in _by_order(trip.going)
             if booking.member_id != member and assignment.get(booking.member_id) == room]
    return ", ".join(names) if names else NOBODY_ELSE


# ----- who is who ----------------------------------------------------------------------------------


def _units(trip: Trip) -> list[_Unit]:
    """Going bookings, joined into units wherever the organiser has kept people together. Sign-up order."""
    bookings = _by_order(trip.going)
    parent = {booking.member_id: booking.member_id for booking in bookings}

    def root(member: int) -> int:
        while parent[member] != member:
            member = parent[member]
        return member

    for group in trip.groups:
        members = [member for member in group if member in parent]
        for first, second in zip(members, members[1:]):
            parent[root(first)] = root(second)
    joined: dict[int, list[Booking]] = {}
    for booking in bookings:
        joined.setdefault(root(booking.member_id), []).append(booking)
    units = []
    for group_bookings in joined.values():
        pins = [trip.pins[booking.member_id] for booking in group_bookings if booking.member_id in trip.pins]
        accessible = any(booking.member_id in trip.needs_access for booking in group_bookings)
        units.append(_Unit(group_bookings, pins[0] if pins else None, accessible))
    units.sort(key=lambda unit: unit.order)
    return units


def _mutual_partners(trip: Trip, record: ClubRecord) -> dict[int, set[int]]:
    """member id -> the members who named them and whom they named (K1). Unknown addresses do nothing."""
    by_address = {member.email.strip().lower(): member.id for member in record.members.values() if member.active}
    named = {
        member_id: {by_address[address] for address in addresses
                    if address in by_address and by_address[address] != member_id}
        for member_id, addresses in trip.bunk_requests.items()
    }
    partners: dict[int, set[int]] = {}
    for member_id, others in named.items():
        for other in others:
            if member_id in named.get(other, set()):
                partners.setdefault(member_id, set()).add(other)
    return partners


def _unit_of(trip: Trip, member_id: int) -> _Unit:
    for unit in _units(trip):
        if member_id in unit.members:
            return unit
    raise not_found("booking")


def _room_named(trip: Trip, name: str) -> Room:
    for room in trip.rooms:
        if room.name == name:
            return room
    raise bad_request(f"There is no room called {name} on this trip.", "no_such_room")


def _addresses(value: object, member: Member, limit: int) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise bad_request("The bunkmates must be given as a list of email addresses.", "with_bad")
    own = member.email.strip().lower()
    emails: list[str] = []
    for item in value:
        address = item.strip().lower()
        if address and address != own and address not in emails:
            emails.append(address)
    if len(emails) > limit:
        raise bad_request(f"You can name at most {limit} bunkmates.", "too_many_bunkmates")
    return emails


def _occupant(trip: Trip, record: ClubRecord, booking: Booking) -> dict:
    member = record.member(booking.member_id)
    return {
        "member_id": booking.member_id,
        "name": member.name if member else "Former member",
        "phone": member.phone if member else "",
        "guest_name": booking.guest_name,
        "pinned": booking.member_id in trip.pins,
    }


def _short(record: ClubRecord, member_id: int) -> str:
    member = record.member(member_id)
    return member.short_name if member else "Former member"


def _by_order(bookings: list[Booking]) -> list[Booking]:
    return sorted(bookings, key=lambda booking: booking.seq)

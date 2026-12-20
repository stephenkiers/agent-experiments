"""Rooms and bunkmates: who sleeps where on a trip with a hut.

- Only organisers set the rooms, pin people to a room and keep people together (KD1).
- A member names the people they would like to share with. A name counts only when it is mutual:
  A names B and B names A (K1). Unknown addresses are kept and do nothing (K6).
- `keep_plan` works out the beds after every change to the trip. A person who has a bed keeps it
  (K8) unless an organiser's pin (K7), an accessible need (K9) or a group that must not be split (K12)
  moves them. Someone who needs an accessible room is put in one, moving a person who does not need
  it to a plain room with a free bed if that is the only way; nobody is left without a bed to make
  room (K9). Someone who needs no stairs is never put in a room they do not need. That is a rule of
  this club, not of the hut.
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
    reply: dict = {}
    if "with" in body:
        emails = _addresses(body["with"], member, max_bunkmates)
        if emails:
            trip.bunk_requests[member.id] = emails
        else:
            trip.bunk_requests.pop(member.id, None)  # an empty list clears the earlier one (KD2)
        reply["with"] = emails
    if "accessible" in body:
        need = checks.yes_or_no(body, "accessible", "accessible choice")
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
    others = sum(_beds_held(trip, booking) for booking in trip.going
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
    if len({trip.pins[member] for member in merged if member in trip.pins}) > 1:
        raise Refusal(409, "Some of them are pinned to different rooms, so they cannot be kept together.",
                      "pins_clash")
    if not _any_room_holds(trip, merged):
        raise Refusal(409, "No room has enough beds for all of them together, so nothing has changed.",
                      "group_too_big")
    trip.groups = kept + [sorted(merged)]


def _any_room_holds(trip: Trip, group: set[int]) -> bool:
    """Is there a room that could hold this whole group, with the others already in it left as they are?"""
    seats = sum(booking.seats for booking in trip.going if booking.member_id in group)
    accessible = any(member in trip.needs_access for member in group)
    for room in trip.rooms:
        if accessible and not room.accessible:
            continue
        others = sum(_beds_held(trip, booking) for booking in trip.going
                     if trip.beds.get(booking.member_id) == room.name and booking.member_id not in group)
        if room.beds - others >= seats:
            return True
    return False


def organiser_view(trip: Trip, record: ClubRecord) -> dict:
    going = _by_order(trip.going)
    rooms = []
    for room in trip.rooms:
        here = [booking for booking in going if trip.beds.get(booking.member_id) == room.name]
        rooms.append({
            "name": room.name, "beds": room.beds, "accessible": room.accessible,
            "free": room.beds - sum(_beds_held(trip, booking) for booking in here),
            "occupants": [_occupant(trip, record, booking) for booking in here],
        })
    unplaced = [_occupant(trip, record, booking) for booking in going if booking.member_id not in trip.beds]
    unplaced += [_occupant(trip, record, booking) for booking in going
                 if booking.member_id in trip.beds and booking.member_id in trip.guests_unplaced]
    return {"rooms": rooms, "unplaced": unplaced, "unmet_requests": _unmet_requests(trip, record)}


def member_view(trip: Trip, record: ClubRecord, viewer_id: int) -> dict:
    room = trip.beds.get(viewer_id) if trip.is_going(viewer_id) else None
    if room is None:
        return {"room": None, "mates": []}
    mates = [{"name": name} for name in _housemates(trip, record, trip.beds, viewer_id, room)]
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
    _keep_settled(plan, previous)
    _seat_accessible(plan)
    partners = _mutual_partners(trip, record)
    index_of = {member: index for index, unit in enumerate(units) for member in unit.members}
    _seat_pairs(plan, partners, index_of)
    _seat_the_rest(plan, partners)
    _join_partners(plan, partners, index_of)
    assignment: dict[int, str] = {}
    guests_out: list[int] = []
    for index, unit in enumerate(units):
        room = plan.placed.get(index)
        if room is not None:
            for member in unit.members:
                assignment[member] = room
            if index in plan.lean:
                guests_out += [booking.member_id for booking in unit.bookings if booking.guest_name]
    trip.beds = assignment
    trip.guests_unplaced = sorted(guests_out)
    _tell_of_rooms(trip, record, notices, assignment)


class _Plan:
    """The beds handed out so far in one settling: which unit is in which room, and how full each room is.

    `used` is how many beds each placed unit holds. A unit in `lean` holds its members' beds but not
    its guest's (K14): the guest is left unplaced rather than anyone being moved out."""

    def __init__(self, rooms: dict[str, Room], units: list[_Unit], fill: str):
        self.rooms = rooms
        self.units = units
        self.fill = fill
        self.placed: dict[int, str] = {}
        self.used: dict[int, int] = {}
        self.lean: set[int] = set()
        self.occupied = {name: 0 for name in rooms}

    def free(self, room: str) -> int:
        return self.rooms[room].beds - self.occupied[room]

    def fits(self, room: str, unit: _Unit) -> bool:
        return self.free(room) >= unit.seats

    def put(self, index: int, room: str, seats: int | None = None) -> None:
        seats = self.units[index].seats if seats is None else seats
        self.placed[index] = room
        self.used[index] = seats
        self.occupied[room] += seats

    def lift(self, index: int) -> None:
        room = self.placed.pop(index)
        self.occupied[room] -= self.used.pop(index)
        self.lean.discard(index)

    def grow(self, index: int) -> None:
        """Give a lean unit its guest's bed, if there is one."""
        room = self.placed[index]
        extra = self.units[index].seats - self.used[index]
        if self.free(room) >= extra:
            self.occupied[room] += extra
            self.used[index] += extra
            self.lean.discard(index)

    def choose(self, options: list[str]) -> str:
        """Where to put someone among rooms that all have room: the first, or the emptiest (K4)."""
        if self.fill == "spread":
            return max(options, key=self.free)
        return options[0]

    def room_names(self, accessible: bool) -> list[str]:
        return [name for name, room in self.rooms.items() if room.accessible == accessible]

    def snapshot(self) -> tuple[dict[int, str], dict[str, int], dict[int, int], set[int]]:
        return dict(self.placed), dict(self.occupied), dict(self.used), set(self.lean)

    def restore(self, saved: tuple[dict[int, str], dict[str, int], dict[int, int], set[int]]) -> None:
        self.placed, self.occupied, self.used, self.lean = saved


def _place_pinned(plan: _Plan) -> None:
    """An organiser's placement beats every rule and every request (K7)."""
    for index, unit in enumerate(plan.units):
        if unit.pin is not None and plan.fits(unit.pin, unit):
            plan.put(index, unit.pin)


def _keep_settled(plan: _Plan, previous: dict[int, str]) -> None:
    """Whoever already has a bed keeps it, if their room still has the beds and suits them (K8).

    Everyone's member gets their bed first, so no one who had a bed is pushed out by someone's new
    guest. A booking that has gained a guest keeps its member's bed; the guest gets the next bed free
    in that room, if there is one (K14)."""
    homed: list[tuple[int, str]] = []
    for index, unit in enumerate(plan.units):
        if index in plan.placed:
            continue
        homes = {previous[member] for member in unit.members if member in previous}
        if len(homes) != 1:
            continue
        home = homes.pop()
        if plan.rooms[home].accessible or not unit.accessible:
            homed.append((index, home))
    for index, home in homed:
        unit = plan.units[index]
        # a single booking can keep its member's bed without the guest's; a group is kept whole (K12)
        need = unit.seats if len(unit.bookings) > 1 else 1
        if plan.free(home) >= need:
            plan.put(index, home, need)
            if need < unit.seats:
                plan.lean.add(index)
    for index, _home in homed:
        if index in plan.lean:
            plan.grow(index)


def _seat_pairs(plan: _Plan, partners: dict[int, set[int]], index_of: dict[int, int]) -> None:
    """Mutual bunkmates who both still need a bed are seated together, in one plain room that holds them all (K1).

    This is done before anyone without a request is seated, so the pair is not split by someone else."""
    waiting = [index for index, unit in enumerate(plan.units) if index not in plan.placed and not unit.accessible]
    linked: dict[int, set[int]] = {index: set() for index in waiting}
    for index in waiting:
        for member in plan.units[index].members:
            for other in partners.get(member, ()):
                other_index = index_of.get(other)
                if other_index in linked and other_index != index:
                    linked[index].add(other_index)
    seen: set[int] = set()
    for start in waiting:
        if start in seen:
            continue
        group, stack = [], [start]
        seen.add(start)
        while stack:
            current = stack.pop()
            group.append(current)
            for following in linked[current]:
                if following not in seen:
                    seen.add(following)
                    stack.append(following)
        if len(group) < 2:
            continue
        seats = sum(plan.units[index].seats for index in group)
        options = [name for name in plan.room_names(False) if plan.free(name) >= seats]
        if options:
            room = plan.choose(options)
            for index in sorted(group):
                plan.put(index, room)


def _join_partners(plan: _Plan, partners: dict[int, set[int]], index_of: dict[int, int]) -> None:
    """A mutual pair in two rooms is brought together, if a room can take one of them or both
    without moving anyone else (K1, K8). Pinned people and people with a guest left unplaced stay put."""
    for member in sorted(partners):
        for other in sorted(partners[member]):
            if other < member:
                continue  # each pair once
            a, b = index_of.get(member), index_of.get(other)
            if a is None or b is None or a == b or a not in plan.placed or b not in plan.placed:
                continue
            if plan.placed[a] == plan.placed[b]:
                continue
            for target in [plan.placed[a], plan.placed[b]] + list(plan.rooms):
                movers = [index for index in (a, b) if plan.placed[index] != target]
                if not movers or not all(_may_move(plan, index, target) for index in movers):
                    continue
                if sum(plan.units[index].seats for index in movers) > plan.free(target):
                    continue
                for index in movers:
                    plan.lift(index)
                    plan.put(index, target)
                break


def _may_move(plan: _Plan, index: int, target: str) -> bool:
    unit = plan.units[index]
    return unit.pin is None and index not in plan.lean and plan.rooms[target].accessible == unit.accessible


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
         if placed_in == room and not plan.units[index].accessible and plan.units[index].pin is None
         and index not in plan.lean),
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

    Plain rooms are used first, so accessible rooms stay free for the people who need them."""
    index_of = {member: index for index, unit in enumerate(plan.units) for member in unit.members}
    plain_rooms = plan.room_names(False)
    accessible_rooms = plan.room_names(True)
    for index, unit in enumerate(plan.units):
        if index in plan.placed or unit.accessible:
            continue
        room = _partners_room(plan, unit, partners, index_of)
        if room is None:
            options = [name for name in plain_rooms if plan.fits(name, unit)] or \
                      [name for name in accessible_rooms if plan.fits(name, unit)]
            if options:
                room = plan.choose(options)
        if room is not None:
            plan.put(index, room)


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
    names = _housemates(trip, record, assignment, member, room)
    return ", ".join(names) if names else NOBODY_ELSE


def _housemates(trip: Trip, record: ClubRecord, assignment: dict[int, str], viewer_id: int, room: str) -> list[str]:
    """Everyone in the room but the viewer, by short name, with guests (a guest is "Mary O.'s guest")."""
    names: list[str] = []
    for booking in _by_order(trip.going):
        member = booking.member_id
        if assignment.get(member) != room:
            continue
        if member != viewer_id:
            names.append(_short(record, member))
        if booking.guest_name and member not in trip.guests_unplaced:
            names.append("your guest" if member == viewer_id else f"{_short(record, member)}'s guest")
    return names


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
        "guest_unplaced": booking.member_id in trip.guests_unplaced,
        "pinned": booking.member_id in trip.pins,
    }


def _beds_held(trip: Trip, booking: Booking) -> int:
    """Beds a booking holds: its guest's bed only if the guest has one (K14)."""
    return 1 if booking.member_id in trip.guests_unplaced else booking.seats


def _unmet_requests(trip: Trip, record: ClubRecord) -> list[dict]:
    """Mutual bunkmate requests, both people going, who do not share a room: for the organiser to see."""
    going = {booking.member_id for booking in trip.going}
    partners = _mutual_partners(trip, record)
    unmet = []
    for member in sorted(partners):
        for other in sorted(partners[member]):
            if other > member and member in going and other in going and trip.beds.get(member) != trip.beds.get(other):
                unmet.append({"member_id": member, "name": _full(record, member),
                              "with_member_id": other, "with_name": _full(record, other)})
    return unmet


def _full(record: ClubRecord, member_id: int) -> str:
    member = record.member(member_id)
    return member.name if member else "Former member"


def _short(record: ClubRecord, member_id: int) -> str:
    member = record.member(member_id)
    return member.short_name if member else "Former member"


def _by_order(bookings: list[Booking]) -> list[Booking]:
    return sorted(bookings, key=lambda booking: booking.seq)

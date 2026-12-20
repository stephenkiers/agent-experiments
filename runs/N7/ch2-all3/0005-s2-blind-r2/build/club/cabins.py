"""The room plan for a hut trip: who sleeps where.

When rules disagree, the one higher in this list wins:

1. A group is never split (K12). If no room has beds for all of them, none of them gets a bed.
2. An organiser's placement (`pins`) holds through every re-sort (K7).
3. Someone who needs an accessible room gets one (K9). People who do not need it are moved out
   of that room to make space, but only if every one of them can be put somewhere else.
4. A bunkmate request is used only when it is mutual (K1), to choose between rooms.
5. Empty beds are handed out by the club's `cabin_fill` setting (K4).

A settled plan stays settled (K8): `arrange` moves someone only when a rule above needs it, and
everyone whose room changed is told by mail, once per change.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import checks
from . import notices as tell
from .notices import Notice
from .records import Booking, ClubRecord, Member, Room, Trip
from .refusals import Refusal, bad_request
from .settings import ClubSettings

NO_BED_YET = "to be confirmed by the organiser"


@dataclass
class Unit:
    """People who must share one room: a group, or one booking with its guest. Sorted by sign-up."""

    bookings: list[Booking]

    @property
    def members(self) -> list[int]:
        return [booking.member_id for booking in self.bookings]

    @property
    def seats(self) -> int:
        return sum(booking.seats for booking in self.bookings)

    @property
    def order(self) -> int:
        return self.bookings[0].order


def units_of(trip: Trip) -> list[Unit]:
    """The going bookings, joined into one unit wherever a group ties them together."""
    going = {booking.member_id for booking in trip.going}
    parent = {member_id: member_id for member_id in going}

    def root(member_id: int) -> int:
        while parent[member_id] != member_id:
            member_id = parent[member_id]
        return member_id

    for group in trip.groups:
        members = [member_id for member_id in group if member_id in going]
        for other in members[1:]:
            parent[root(other)] = root(members[0])
    joined: dict[int, list[Booking]] = {}
    for booking in trip.going:
        joined.setdefault(root(booking.member_id), []).append(booking)
    units = [Unit(sorted(bookings, key=lambda booking: booking.order)) for bookings in joined.values()]
    return sorted(units, key=lambda unit: unit.order)


def room_named(trip: Trip, name: str | None) -> Room | None:
    for room in trip.rooms:
        if room.name == name:
            return room
    return None


def beds_taken(trip: Trip, room_name: str, leaving: set[int] = frozenset()) -> int:
    """Seats taken in a room, not counting the people in `leaving`."""
    seats = {booking.member_id: booking.seats for booking in trip.going}
    return sum(seats[member_id] for member_id, name in trip.seating.items()
               if name == room_name and member_id in seats and member_id not in leaving)


def beds_free(trip: Trip, room: Room, leaving: set[int] = frozenset()) -> int:
    return room.beds - beds_taken(trip, room.name, leaving)


def _fits(trip: Trip, room: Room, unit: Unit) -> bool:
    return beds_free(trip, room, leaving=set(unit.members)) >= unit.seats


def _best_room(trip: Trip, rooms: list[Room], unit: Unit, settings: ClubSettings) -> Room | None:
    """The room to use among `rooms`: by the club's fill setting."""
    fitting = [room for room in rooms if _fits(trip, room, unit)]
    if not fitting:
        return None
    if settings.cabin_fill == "spread":
        return max(fitting, key=lambda room: beds_free(trip, room))
    return fitting[0]


def _room_of(trip: Trip, unit: Unit) -> str | None:
    """The room a unit is in, or None if it has no bed (or its people are apart)."""
    rooms = {trip.seating.get(member_id) for member_id in unit.members}
    return rooms.pop() if len(rooms) == 1 else None


def _pin_of(trip: Trip, unit: Unit) -> str | None:
    return next((trip.pins[member_id] for member_id in unit.members if member_id in trip.pins), None)


def _seat(trip: Trip, unit: Unit, room_name: str) -> None:
    for member_id in unit.members:
        trip.seating[member_id] = room_name


def _unseat(trip: Trip, unit: Unit) -> None:
    for member_id in unit.members:
        trip.seating.pop(member_id, None)


def is_accessible(trip: Trip, room_name: str | None) -> bool:
    room = room_named(trip, room_name)
    return bool(room and room.accessible)


def mutual_mates(trip: Trip, record: ClubRecord, members: list[int]) -> set[int]:
    """Members outside `members` whom someone in `members` named and who named them back (K1)."""
    by_address = {member.email.strip().lower(): member.id for member in record.members.values() if member.active}
    found: set[int] = set()
    for member_id in members:
        own = record.member(member_id)
        if own is None:
            continue
        for address in trip.bunk_requests.get(member_id, []):
            other = by_address.get(address)
            if other is None or other in members:
                continue
            if own.email.strip().lower() in trip.bunk_requests.get(other, []):
                found.add(other)
    return found


# ----- the plan -----------------------------------------------------------------------------------

def arrange(trip: Trip, record: ClubRecord, settings: ClubSettings, notices: list[Notice],
            grown: frozenset[int] = frozenset(), replan: bool = False) -> None:
    """Bring the plan up to date with the rules, and tell anyone whose room has changed.

    `grown`: members whose booking has just grown (a guest added); their booking is seated afresh.
    `replan`: a mutual request or a new room list has just been made; mates are put together.
    """
    units = units_of(trip)
    had_bed = set(trip.seating)
    _forget_what_no_longer_exists(trip)
    growing = set(trip.guest_growth) | set(grown)
    prefer = _unseat_split_units(trip, units)
    prefer.update(_unseat_grown(trip, units, grown))
    _evict_from_overfull_rooms(trip, units)
    needs = set(trip.accessible_needs)
    _seat_pins(trip, units, settings, needs, growing)
    _seat_accessible(trip, units, settings)
    _seat_the_rest(trip, record, settings, units, prefer)
    if replan:
        _bring_mates_together(trip, record, settings, units)
    # A booking that grew and is still without a bed stays so until a bed is found for it (K14).
    trip.guest_growth = sorted(member_id for member_id in growing
                               if trip.is_going(member_id) and member_id not in trip.seating)
    _tell_of_lost_groups(trip, units, had_bed, record, notices)
    _tell_of_rooms(trip, record, notices)


def _forget_what_no_longer_exists(trip: Trip) -> None:
    going = {booking.member_id for booking in trip.going}
    names = {room.name for room in trip.rooms}
    for member_id, room_name in list(trip.seating.items()):
        if member_id not in going or room_name not in names:
            del trip.seating[member_id]
    for member_id, room_name in list(trip.pins.items()):
        if member_id not in going or room_name not in names:
            del trip.pins[member_id]
    for member_id in list(trip.told_rooms):
        if member_id not in going:
            del trip.told_rooms[member_id]


def _unseat_split_units(trip: Trip, units: list[Unit]) -> dict[int, str]:
    """A group is seated together or not at all. Returns the room each unit had, to prefer again."""
    prefer: dict[int, str] = {}
    for unit in units:
        seated = [member_id for member_id in unit.members if member_id in trip.seating]
        rooms = {trip.seating[member_id] for member_id in seated}
        if len(rooms) > 1 or (seated and len(seated) < len(unit.members)):
            if len(rooms) == 1:
                prefer[unit.order] = rooms.pop()
            _unseat(trip, unit)
    return prefer


def _evict_from_overfull_rooms(trip: Trip, units: list[Unit]) -> None:
    """A room made smaller: the latest arrivals who are not placed by hand leave it."""
    for room in trip.rooms:
        here = [unit for unit in units if _room_of(trip, unit) == room.name]
        while beds_taken(trip, room.name) > room.beds:
            movable = [unit for unit in here if _pin_of(trip, unit) is None]
            if not movable:
                break
            victim = max(movable, key=lambda unit: unit.order)
            _unseat(trip, victim)
            here.remove(victim)


def _unseat_grown(trip: Trip, units: list[Unit], grown: frozenset[int]) -> dict[int, str]:
    """A booking that has grown (a guest added) gives up its bed, to be seated afresh. Others stay put."""
    prefer: dict[int, str] = {}
    for unit in units:
        if not grown.intersection(unit.members):
            continue
        room = _room_of(trip, unit)
        if room is not None:
            prefer[unit.order] = room
        _unseat(trip, unit)
    return prefer


def _seat_pins(trip: Trip, units: list[Unit], settings: ClubSettings, needs: set[int],
               growing: set[int]) -> None:
    for unit in units:
        target = _pin_of(trip, unit)
        if target is None or _room_of(trip, unit) == target:
            continue
        room = room_named(trip, target)
        if room is None:
            continue
        if _fits(trip, room, unit):
            _seat(trip, unit, target)
        elif not growing.intersection(unit.members):
            # A placement by hand holds (K7): people not placed by hand make way for it. A booking that
            # grew with a guest is different: it is left without a bed rather than move anyone (K14).
            _make_room_for(trip, room, unit, units, needs, settings)


def _seat_accessible(trip: Trip, units: list[Unit], settings: ClubSettings) -> None:
    needs = set(trip.accessible_needs)
    accessible = [room for room in trip.rooms if room.accessible]
    for unit in units:
        if not needs.intersection(unit.members) or _pin_of(trip, unit) is not None:
            continue  # a placement by hand beats an accessible need (K7 over K9)
        if is_accessible(trip, _room_of(trip, unit)):
            continue
        spot = _best_room(trip, accessible, unit, settings)
        if spot is not None:
            _seat(trip, unit, spot.name)
            continue
        for room in accessible:
            if _make_room_for(trip, room, unit, units, needs, settings):
                break


def _make_room_for(trip: Trip, room: Room, unit: Unit, units: list[Unit], needs: set[int],
                   settings: ClubSettings, keep: set[int] = frozenset()) -> bool:
    """Seat `unit` in `room`, moving out the people who may be moved. Seats it and returns True, or
    changes nothing and returns False. Placed-by-hand people, people needing an accessible room, and
    those in `keep` are never moved."""
    saved = dict(trip.seating)
    _unseat(trip, unit)  # its own bed, wherever it is, is free to be used
    occupants = [other for other in units
                 if other is not unit and _room_of(trip, other) == room.name
                 and _pin_of(trip, other) is None and not needs.intersection(other.members)
                 and not keep.intersection(other.members)]
    others = sorted((other_room for other_room in trip.rooms if other_room.name != room.name),
                    key=lambda other_room: other_room.accessible)  # ordinary rooms first
    for victim in sorted(occupants, key=lambda other: -other.order):
        if _fits(trip, room, unit):
            break
        destination = _best_room(trip, others, victim, settings)
        if destination is not None:
            _seat(trip, victim, destination.name)
    if _fits(trip, room, unit):
        _seat(trip, unit, room.name)
        return True
    trip.seating.clear()
    trip.seating.update(saved)
    return False


def _bring_mates_together(trip: Trip, record: ClubRecord, settings: ClubSettings, units: list[Unit]) -> None:
    """A mutual request or a new room list: a unit moves in with its mutual mate where that can be
    done. Pinned people do not move; an accessible need keeps its accessible room; others stay out of
    accessible rooms. A move that cannot be made changes nothing."""
    needs = set(trip.accessible_needs)
    for unit in sorted(units, key=lambda unit: unit.order):
        if _pin_of(trip, unit) is not None:
            continue
        mates = mutual_mates(trip, record, unit.members)
        for mate in sorted(mates):
            room = room_named(trip, trip.seating.get(mate))
            if room is None or room.name == _room_of(trip, unit):
                continue
            if needs.intersection(unit.members) != set() and not room.accessible:
                continue
            if room.accessible and not needs.intersection(unit.members):
                continue
            keep = mates | set(unit.members)
            if _make_room_for(trip, room, unit, units, needs, settings, keep=keep):
                break


def _seat_the_rest(trip: Trip, record: ClubRecord, settings: ClubSettings, units: list[Unit],
                   prefer: dict[int, str]) -> None:
    needs = set(trip.accessible_needs)
    # People with a mutual mate are seated first, so the mate can be found a bed beside them (K1).
    ordered = sorted(units, key=lambda unit: (not mutual_mates(trip, record, unit.members), unit.order))
    for unit in ordered:
        if _room_of(trip, unit) is not None or _pin_of(trip, unit) is not None:
            continue  # a pinned unit that cannot be given its room stays without one, for the organiser
        rooms = [room for room in trip.rooms if room.accessible] if needs.intersection(unit.members) \
            else list(trip.rooms)
        mate_rooms = {trip.seating[mate] for mate in mutual_mates(trip, record, unit.members)
                      if mate in trip.seating}
        spot = None
        preferred = room_named(trip, prefer.get(unit.order))
        if preferred is not None and preferred in rooms and _fits(trip, preferred, unit):
            spot = preferred
        if spot is None:
            spot = _best_room(trip, [room for room in rooms if room.name in mate_rooms], unit, settings)
        if spot is None:
            spot = _best_room(trip, rooms, unit, settings)
        if spot is not None:
            _seat(trip, unit, spot.name)


def _tell_of_rooms(trip: Trip, record: ClubRecord, notices: list[Notice]) -> None:
    """Mail each going member whose room differs from the one they were last told, and only that."""
    for booking in trip.going:
        member_id = booking.member_id
        room = trip.seating.get(member_id)
        told = trip.told_rooms.get(member_id)
        if room == told:
            continue
        if room is None:
            del trip.told_rooms[member_id]
            notices.append(Notice(tell.ROOM_MOVED, member_id, trip.id,
                                  {"room": NO_BED_YET, "mates": ""}))
        else:
            trip.told_rooms[member_id] = room
            kind = tell.ROOM_MOVED if told is not None else tell.ROOM_PLACED
            notices.append(Notice(kind, member_id, trip.id,
                                  {"room": room, "mates": _mates_text(trip, record, member_id, room)}))


def _room_names(trip: Trip, record: ClubRecord, room_name: str, leave_out: int | None) -> list[str]:
    """Who shares a room, by short name, with each guest named after the member who brought them.
    `leave_out` is the member asking, who is not named to themselves (their guest still is)."""
    names: list[str] = []
    for booking in trip.going:
        if trip.seating.get(booking.member_id) != room_name:
            continue
        short = _short(record, booking.member_id)
        if booking.member_id != leave_out:
            names.append(short)
        if booking.guest_name:
            names.append(f"{booking.guest_name} (guest of {short})")
    return names


def _mates_text(trip: Trip, record: ClubRecord, member_id: int, room_name: str) -> str:
    names = _room_names(trip, record, room_name, member_id)
    return ", ".join(names) if names else "nobody else yet"


def _tell_of_lost_groups(trip: Trip, units: list[Unit], had_bed: set[int], record: ClubRecord,
                         notices: list[Notice]) -> None:
    """A group that had beds and now has none cannot be split (K12), so the trip's contacts are told
    who is without a bed, to act on it."""
    for unit in units:
        if len(unit.members) < 2 or _room_of(trip, unit) is not None:
            continue
        if not had_bed.intersection(unit.members):
            continue
        people = ", ".join(_full(record, member_id) for member_id in unit.members)
        notices.append(Notice(tell.ROOM_UNPLACED, None, trip.id, {"people": people}))


def _short(record: ClubRecord, member_id: int) -> str:
    member = record.member(member_id)
    return member.short_name if member else "Former member"


def _full(record: ClubRecord, member_id: int) -> str:
    member = record.member(member_id)
    return member.name if member else "Former member"


def let_go(trip: Trip, member_id: int) -> None:
    """Someone leaves the trip: they give up their bed and their placement by hand."""
    trip.seating.pop(member_id, None)
    trip.pins.pop(member_id, None)
    trip.told_rooms.pop(member_id, None)


# ----- requests from the organiser and from members -----------------------------------------------

def read_rooms(body: dict) -> list[Room]:
    """The rooms sent with `PUT /trips/{id}/rooms`. Names are unique within the trip."""
    if "rooms" not in body:
        raise bad_request("Please give the rooms.", "rooms_required")
    raw = body["rooms"]
    if not isinstance(raw, list):
        raise bad_request("The rooms must be a list.", "rooms_bad")
    rooms: list[Room] = []
    names: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            raise bad_request("Each room must be given with a name and a number of beds.", "room_bad")
        name = checks.text(item, "name", "room name") or ""
        if not name:
            raise bad_request("Please give each room a name.", "room_name_required")
        if name.lower() in names:
            raise bad_request(f"There are two rooms called {name}; room names must be unique.", "room_name_taken")
        names.add(name.lower())
        rooms.append(Room(name, checks.whole_number(item, "beds", "number of beds"),
                          checks.yes_or_no(item, "accessible", "accessible flag")))
    return rooms


def check_new_rooms(trip: Trip, rooms: list[Room]) -> None:
    """Refuse a new list of rooms that would undo a placement by hand. Changes nothing."""
    by_name = {room.name: room for room in rooms}
    load: dict[str, int] = {}
    for unit in units_of(trip):
        target = _pin_of(trip, unit)
        if target is None:
            continue
        if target not in by_name:
            raise Refusal(409, f"Someone is placed in {target} by hand, so that room cannot be taken away yet.",
                          "room_placed_by_hand")
        load[target] = load.get(target, 0) + unit.seats
    for name, seats in load.items():
        if seats > by_name[name].beds:
            raise Refusal(409, f"The people placed by hand in {name} need {seats} beds, so it cannot be made "
                               f"smaller than that.", "room_too_small")


def set_requests(trip: Trip, record: ClubRecord, member_id: int, body: dict, max_bunkmates: int) -> None:
    """A member names who they would like to share with, and whether they need an accessible room.

    Addresses that belong to no member are kept and do nothing, and the answer never says which
    addresses are members (K6). A new list replaces the old one (KD2). Every field is checked before
    anything is changed, so a refused call changes nothing.
    """
    if "with" not in body and "accessible" not in body:
        raise bad_request("Please say who you would like to share with, or whether you need an accessible room.",
                          "bunkmates_required")
    addresses: list[str] | None = None
    if "with" in body:
        raw = body["with"]
        if not isinstance(raw, list) or any(not isinstance(address, str) for address in raw):
            raise bad_request("The people to share with must be a list of email addresses.", "with_bad")
        own = record.member(member_id)
        own_address = own.email.strip().lower() if own else ""
        addresses = []
        for address in raw:
            address = address.strip().lower()
            if address and address != own_address and address not in addresses:
                addresses.append(address)
        if len(addresses) > max_bunkmates:
            raise bad_request(f"You can name at most {max_bunkmates} people to share with.", "too_many_bunkmates")
    needs: bool | None = None
    if "accessible" in body:
        needs = checks.yes_or_no(body, "accessible", "accessible need")
    # Everything has been checked; now change the trip.
    if addresses is not None:
        if addresses:
            trip.bunk_requests[member_id] = addresses
        else:
            trip.bunk_requests.pop(member_id, None)
    if needs is not None:
        if needs and member_id not in trip.accessible_needs:
            trip.accessible_needs.append(member_id)
        if not needs and member_id in trip.accessible_needs:
            trip.accessible_needs.remove(member_id)


def place_by_hand(trip: Trip, member_id: int, room_name: str | None) -> None:
    """An organiser puts someone in a room (K7), or lifts a placement by hand with no room given."""
    if room_name is None:
        trip.pins.pop(member_id, None)
        return
    room = room_named(trip, room_name)
    if room is None:
        raise bad_request(f"There is no room called {room_name} on this trip.", "no_such_room")
    unit = next((unit for unit in units_of(trip) if member_id in unit.members), None)
    if unit is None:
        raise Refusal(409, "Only people going on the trip can be placed in a room.", "not_going")
    if not _fits(trip, room, unit):
        raise Refusal(409, f"There is no bed for them in {room.name}, which is full.", "room_full")
    for other in unit.members:  # the whole group goes, or nobody does
        trip.pins[other] = room.name
    _seat(trip, unit, room.name)


def join_together(trip: Trip, record: ClubRecord, member_ids: list[int]) -> None:
    """Keep these people in one room (K12). Fewer than two dissolves the groups they are in."""
    for member_id in member_ids:
        member = record.member(member_id)
        if member is None or not member.active:
            raise bad_request("Each person to keep together must be a member of the club.", "not_a_member")
    if len(member_ids) < 2:
        trip.groups = [group for group in trip.groups if not set(group) & set(member_ids)]
        return
    merged = set(member_ids)
    remaining = [list(group) for group in trip.groups]
    changed = True
    while changed:
        changed = False
        for group in list(remaining):
            if set(group) & merged:
                merged |= set(group)
                remaining.remove(group)
                changed = True
    going = {booking.member_id for booking in trip.going}
    members = sorted(member for member in merged if member in going)
    pins = {trip.pins[member] for member in members if member in trip.pins}
    if len(pins) > 1:
        raise Refusal(409, "Some of them are placed by hand in different rooms, so they cannot be kept together.",
                      "pinned_apart")
    if pins and members:
        room = room_named(trip, pins.pop())
        seats = sum(booking.seats for booking in trip.going if booking.member_id in members)
        if room is None or beds_free(trip, room, leaving=set(members)) < seats:
            raise Refusal(409, "There is no bed in their room for all of them together.", "room_full")
    trip.groups = remaining + [sorted(merged)]


# ----- what people are shown ----------------------------------------------------------------------

def cabins_view(trip: Trip, record: ClubRecord, viewer: Member) -> dict:
    """Organisers see every room, the people in it and the phones. A member sees only their own room,
    as the others in it are named: first name and an initial. Waiting people see no room."""
    if viewer.organiser:
        rooms = []
        for room in trip.rooms:
            occupants = [_occupant(record, booking) for booking in trip.going
                         if trip.seating.get(booking.member_id) == room.name]
            rooms.append({"name": room.name, "beds": room.beds, "accessible": room.accessible,
                          "free": beds_free(trip, room), "occupants": occupants})
        unplaced = [{"member_id": booking.member_id, "name": _full(record, booking.member_id)}
                    for booking in trip.going if booking.member_id not in trip.seating]
        return {"rooms": rooms, "unplaced": unplaced}
    room_name = trip.seating.get(viewer.id) if trip.is_going(viewer.id) else None
    if room_name is None:
        return {"room": None, "mates": []}
    mates = [{"name": name} for name in _room_names(trip, record, room_name, viewer.id)]
    return {"room": room_name, "mates": mates}


def _occupant(record: ClubRecord, booking: Booking) -> dict:
    member = record.member(booking.member_id)
    return {"member_id": booking.member_id, "name": _full(record, booking.member_id),
            "phone": member.phone if member else "", "guest_name": booking.guest_name}

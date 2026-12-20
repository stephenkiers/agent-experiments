"""Who sleeps where: the rules that fill a trip's rooms.

`arrange` is safe to call at any time and a second call changes nothing. In order of strength:

1. An organiser's hand placement holds until it is lifted. No room is ever overfilled.
2. A *unit* (a booking with its guest, or a group marked "together") is in one room, or has no
   beds at all.
3. A unit with someone who cannot manage stairs is in an accessible room, or has no beds. People
   who do not need that room are moved to make way, but only if each of them still gets a bed.
4. Otherwise whoever has a bed stays in it.
5. Whoever has no bed gets one: beside a mutual bunkmate if possible, else by the `cabin_fill`
   setting.

Who goes first when beds are short: people who cannot manage stairs, then marked groups (largest
first), then people with a mutual bunkmate, then everyone else by sign-up order.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

from .membership import same_address
from .records import ClubRecord, Room, Trip

IN_ORDER = "in_order"
SPREAD = "spread"
FILL_CHOICES = (IN_ORDER, SPREAD)

LARGEST_SEARCH = 3  # units moved at once that are tried in every combination


@dataclass(frozen=True)
class Unit:
    """People who must share a room. `members` are in sign-up order."""

    members: tuple[int, ...]
    seats: int
    order: int
    step_free: bool
    pin: str | None
    grouped: bool


def units_of(trip: Trip) -> list[Unit]:
    """Everyone with a place, gathered into the units that may not be split."""
    order = {booking.member_id: index for index, booking in enumerate(trip.going)}
    seats = {booking.member_id: booking.seats for booking in trip.going}
    gathered: list[list[int]] = []
    grouped: set[int] = set()
    for group in trip.together:
        present = sorted((m for m in group if m in order), key=order.get)
        if present:
            gathered.append(present)
            grouped.update(present)
    gathered += [[member_id] for member_id in order if member_id not in grouped]
    return [Unit(members=tuple(members),
                 seats=sum(seats[m] for m in members),
                 order=order[members[0]],
                 step_free=any(m in trip.step_free for m in members),
                 pin=next((trip.pins[m] for m in members if m in trip.pins), None),
                 grouped=members[0] in grouped)
            for members in gathered]


def free_beds(trip: Trip, room: Room, ignoring: tuple[int, ...] = ()) -> int:
    """Beds not taken in the room, counting anyone in `ignoring` as not there."""
    taken = sum(booking.seats for booking in trip.going
                if trip.beds.get(booking.member_id) == room.name and booking.member_id not in ignoring)
    return room.beds - taken


def arrange(record: ClubRecord, trip: Trip, fill: str) -> None:
    _forget_what_no_longer_applies(trip)
    units = units_of(trip)
    _empty_overfull_rooms(trip, units)
    _honour_hand_placements(trip, units)
    _Sorter(record, trip, units, fill).seat_everyone_else()


def _forget_what_no_longer_applies(trip: Trip) -> None:
    going = {booking.member_id for booking in trip.going}
    rooms = {room.name for room in trip.rooms}
    for places in (trip.beds, trip.pins):
        for member_id, room_name in list(places.items()):
            if member_id not in going or room_name not in rooms:
                del places[member_id]


def _lift(trip: Trip, unit: Unit) -> None:
    for member_id in unit.members:
        trip.beds.pop(member_id, None)


def _put(trip: Trip, unit: Unit, room: Room) -> None:
    for member_id in unit.members:
        trip.beds[member_id] = room.name


def _empty_overfull_rooms(trip: Trip, units: list[Unit]) -> None:
    """A shrunk room or an added guest: hand placements stay longest, then those who cannot
    manage stairs, then the earliest sign-ups."""
    for room in trip.rooms:
        while free_beds(trip, room) < 0:
            inside = [u for u in units if any(trip.beds.get(m) == room.name for m in u.members)]
            _lift(trip, min(inside, key=lambda u: (u.pin is not None, u.step_free, -u.order)))


def _honour_hand_placements(trip: Trip, units: list[Unit]) -> None:
    rooms = {room.name: room for room in trip.rooms}
    for unit in units:
        if unit.pin is None or all(trip.beds.get(m) == unit.pin for m in unit.members):
            continue
        room = rooms[unit.pin]
        if free_beds(trip, room, ignoring=unit.members) >= unit.seats:
            _put(trip, unit, room)
        else:  # only those the organiser placed there keep their beds
            for member_id in unit.members:
                if trip.beds.get(member_id) != unit.pin:
                    trip.beds.pop(member_id, None)


def mutual_mates(record: ClubRecord, trip: Trip) -> dict[int, set[int]]:
    """Who has named whom and been named back, among those with a place."""
    addresses = {}
    for booking in trip.going:
        member = record.member(booking.member_id)
        if member:
            addresses[member.id] = same_address(member.email)
    mates: dict[int, set[int]] = {member_id: set() for member_id in addresses}
    for first, second in combinations(addresses, 2):
        if addresses[second] in trip.wishes.get(first, []) and addresses[first] in trip.wishes.get(second, []):
            mates[first].add(second)
            mates[second].add(first)
    return mates


class _Sorter:
    """Seats every unit without a hand placement that has no bed, or may not keep the one it has."""

    def __init__(self, record: ClubRecord, trip: Trip, units: list[Unit], fill: str):
        self.trip = trip
        self.units = units
        self.fill = fill
        self.mates = mutual_mates(record, trip)
        self.unit_of = {member_id: unit for unit in units for member_id in unit.members}
        self.were_in: dict[Unit, list[str]] = {}

    def seat_everyone_else(self) -> None:
        waiting = [u for u in self.units if u.pin is None and not self._may_stay(u)]
        for unit in waiting:
            self.were_in[unit] = [self.trip.beds[m] for m in unit.members if m in self.trip.beds]
            _lift(self.trip, unit)
        waiting.sort(key=lambda u: (not u.step_free, not u.grouped, -u.seats if u.grouped else 0,
                                    not self._mate_units(u), u.order))
        for unit in waiting:
            room = self._best_room(unit)
            if room:
                _put(self.trip, unit, room)
            elif unit.step_free:
                self._make_way(unit)

    def _may_stay(self, unit: Unit) -> bool:
        names = {self.trip.beds.get(m) for m in unit.members}
        if len(names) != 1 or None in names:
            return False
        return not unit.step_free or any(r.accessible and r.name in names for r in self.trip.rooms)

    def _mate_units(self, unit: Unit) -> set[Unit]:
        found = {self.unit_of[mate] for member_id in unit.members for mate in self.mates.get(member_id, ())}
        found.discard(unit)
        return found

    def _friends_still_without_beds(self, unit: Unit) -> tuple[int, int]:
        """Beds wanted by the unit plus its direct mates, and by everyone linked through mates."""
        def unseated(u: Unit) -> bool:
            return not any(m in self.trip.beds for m in u.members)

        direct = unit.seats + sum(u.seats for u in self._mate_units(unit) if unseated(u))
        linked, to_visit = {unit}, [unit]
        while to_visit:
            for other in self._mate_units(to_visit.pop()):
                if other not in linked and unseated(other):
                    linked.add(other)
                    to_visit.append(other)
        return direct, sum(u.seats for u in linked)

    def _best_room(self, unit: Unit) -> Room | None:
        open_rooms = [room for room in self.trip.rooms
                      if (room.accessible or not unit.step_free) and free_beds(self.trip, room) >= unit.seats]
        if not open_rooms:
            return None
        mates = {mate for member_id in unit.members for mate in self.mates.get(member_id, ())}
        direct, linked = self._friends_still_without_beds(unit)

        def liking(room: Room) -> tuple:
            free = free_beds(self.trip, room)
            return (self.were_in.get(unit, []).count(room.name),
                    sum(1 for mate in mates if self.trip.beds.get(mate) == room.name),
                    free >= linked,
                    free >= direct,
                    free if self.fill == SPREAD else 0)

        return max(open_rooms, key=liking)  # the first listed wins a tie

    def _make_way(self, unit: Unit) -> None:
        """Move as few people as possible out of an accessible room, each to another bed."""
        choices = []
        for room in self.trip.rooms:
            if not room.accessible:
                continue
            short = unit.seats - free_beds(self.trip, room)
            movable = [u for u in self.units
                       if u.pin is None and not u.step_free
                       and all(self.trip.beds.get(m) == room.name for m in u.members)]
            movable.sort(key=lambda u: (u.seats, -u.order))
            choices += [(room, moved) for moved in _enough_to_free(movable, short)]
        choices.sort(key=lambda choice: sum(u.seats for u in choice[1]))
        for room, moved in choices:
            before = dict(self.trip.beds)
            for other in moved:
                _lift(self.trip, other)
            _put(self.trip, unit, room)
            if all(self._reseat(other) for other in sorted(moved, key=lambda u: -u.seats)):
                return
            self.trip.beds.clear()
            self.trip.beds.update(before)

    def _reseat(self, unit: Unit) -> bool:
        room = self._best_room(unit)
        if room:
            _put(self.trip, unit, room)
        return room is not None


def _enough_to_free(movable: list[Unit], short: int) -> list[tuple[Unit, ...]]:
    """Sets of units whose leaving would free at least `short` beds."""
    found = [chosen
             for size in range(1, min(short, LARGEST_SEARCH, len(movable)) + 1)
             for chosen in combinations(movable, size)
             if sum(u.seats for u in chosen) >= short]
    taken: list[Unit] = []
    for unit in movable:  # for large groups: smallest and latest first until there is room
        if sum(u.seats for u in taken) >= short:
            break
        taken.append(unit)
    if len(taken) > LARGEST_SEARCH and sum(u.seats for u in taken) >= short:
        found.append(tuple(taken))
    return found

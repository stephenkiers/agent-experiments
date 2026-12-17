"""Who sleeps where. Works only on a trip's `CabinPlan`; sends nothing.

The rules, strongest first:

1. People kept together are never split: if no one room holds them all, none gets a bed.
   An organiser's placement is just as strong, and such a person is only ever seated there.
2. Someone who needs an accessible room is only seated in one. Others who do not need it are
   moved out to make way, as long as every one of them still gets a bed.
3. Two people who name each other share a room if they can.
4. Otherwise rooms fill as the `cabin_fill` setting says.

A settled plan stays settled: whoever has a bed that still satisfies the rules keeps it.
A booking with a guest takes two beds in one room.

A *unit* is what moves as one: a single booking, or the bookings of people kept together.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

from .membership import find_member_by_address
from .records import ClubRecord, Room, Seat, Trip
from .settings import FILL_SPREAD


@dataclass(eq=False)
class Unit:
    beds_of: dict[int, int]     # member number -> beds their booking needs
    placed: str | None          # the room an organiser put them in
    needs_access: bool
    has_guest: bool
    mates: set[int]             # outside people they name and are named by
    order: int                  # place in the sign-up order

    @property
    def beds(self) -> int:
        return sum(self.beds_of.values())

    def allows(self, room: Room) -> bool:
        if self.placed is not None:
            return room.name == self.placed
        return room.accessible or not self.needs_access

    def links_with(self, members: set[int]) -> int:
        return len(self.mates & members)

    @property
    def priority(self) -> tuple:
        return (not self.needs_access, len(self.beds_of) == 1, not self.mates, self.order)


def seat_everyone(record: ClubRecord, trip: Trip, fill: str) -> None:
    """Give a bed to everyone going who can have one, moving as few settled people as possible."""
    _Seating(record, trip, fill).run()


def bring_together(record: ClubRecord, trip: Trip, fill: str, member_id: int) -> None:
    """After a member's wishes change: move them, or those they named, into free beds side by side."""
    _Seating(record, trip, fill).bring_together(member_id)


def _mutual_mates(record: ClubRecord, trip: Trip) -> dict[int, set[int]]:
    """For each member, those who named them and were named in return."""
    wishes: dict[int, set[int]] = {}
    for member_id, addresses in trip.cabins.requests.items():
        member = record.member(member_id)
        if member is None or not member.active:
            continue
        named = (find_member_by_address(record, address) for address in addresses)
        wishes[member_id] = {other.id for other in named if other and other.id != member_id}
    return {member_id: {other for other in named if member_id in wishes.get(other, ())}
            for member_id, named in wishes.items()}


class _Seating:
    def __init__(self, record: ClubRecord, trip: Trip, fill: str):
        self.plan = trip.cabins
        self.fill = fill
        self.units = self._units(record, trip)

    def _units(self, record: ClubRecord, trip: Trip) -> list[Unit]:
        plan = self.plan
        going = {booking.member_id: (order, booking) for order, booking in enumerate(trip.going)}
        mates = _mutual_mates(record, trip)
        units, done = [], set()
        for member_id in going:
            if member_id in done:
                continue
            members = [other for other in plan.group_of(member_id) if other in going]
            done.update(members)
            units.append(Unit(
                beds_of={other: going[other][1].seats for other in members},
                placed=next((plan.placed[other] for other in members if other in plan.placed), None),
                needs_access=any(other in plan.accessible for other in members),
                has_guest=any(going[other][1].guest_name for other in members),
                mates=set().union(*(mates.get(other, set()) for other in members)) - set(members),
                order=going[member_id][0],
            ))
        return units

    # ----- beds taken and free --------------------------------------------------------------

    def _free(self, room: Room) -> int:
        return room.beds - sum(seat.beds for seat in self.plan.seats.values() if seat.room == room.name)

    def _occupants(self, room: Room) -> set[int]:
        return {member_id for member_id, seat in self.plan.seats.items() if seat.room == room.name}

    def _room_of(self, unit: Unit) -> Room | None:
        seat = self.plan.seats.get(next(iter(unit.beds_of)))
        return self.plan.room(seat.room) if seat else None

    def _sit(self, unit: Unit, room: Room) -> None:
        for member_id, beds in unit.beds_of.items():
            self.plan.seats[member_id] = Seat(room.name, beds)

    def _stand(self, unit: Unit) -> None:
        for member_id in unit.beds_of:
            self.plan.seats.pop(member_id, None)

    def _fill_key(self, room: Room) -> tuple:
        index = self.plan.rooms.index(room)
        return (-self._free(room), index) if self.fill == FILL_SPREAD else (index,)

    # ----- the sort ------------------------------------------------------------------------

    def run(self) -> None:
        waiting = self._keep_settled()
        for unit in [u for u in waiting if u.placed is not None]:
            room = self.plan.room(unit.placed)
            if room and unit.beds <= self._free(room):
                self._sit(unit, room)
        for cluster in self._clusters([u for u in waiting if u.placed is None]):
            self._seat_cluster(cluster)

    def _keep_settled(self) -> list[Unit]:
        """Keep every bed that still satisfies the rules; return the units still to be seated."""
        previous = self.previous = dict(self.plan.seats)
        self.plan.seats.clear()
        homes: list[tuple[Unit, Room]] = []
        waiting: list[Unit] = []
        for unit in sorted(self.units, key=lambda u: (u.placed is None, not u.needs_access, u.order)):
            held = {m: previous[m] for m in unit.beds_of if m in previous}
            names = {seat.room for seat in held.values()}
            room = self.plan.room(names.pop()) if len(names) == 1 else None
            beds = {m: min(seat.beds, unit.beds_of[m]) for m, seat in held.items()}
            if room and unit.allows(room) and sum(beds.values()) <= self._free(room):
                for member_id, count in beds.items():
                    self.plan.seats[member_id] = Seat(room.name, count)
                homes.append((unit, room))
            else:
                waiting.append(unit)
        # A guest or a newly arrived companion needs more beds, after everyone has kept their own.
        for unit, room in homes:
            self._grow(unit, room, waiting)
        return waiting

    def _grow(self, unit: Unit, room: Room, waiting: list[Unit]) -> None:
        self._stand(unit)
        if unit.beds <= self._free(room):
            self._sit(unit, room)
        else:
            waiting.append(unit)

    def _clusters(self, units: list[Unit]) -> list[list[Unit]]:
        """Units joined by mutual requests, each cluster in an order where each links to an earlier one."""
        left = sorted(units, key=lambda u: u.priority)
        clusters = []
        while left:
            cluster = [left.pop(0)]
            for unit in cluster:  # grows while we walk it
                linked = [other for other in left if unit.mates & other.beds_of.keys()]
                for other in linked:
                    left.remove(other)
                cluster.extend(linked)
            clusters.append(cluster)
        return clusters

    def _seat_cluster(self, queue: list[Unit]) -> None:
        """Seat as much of a cluster side by side as the beds allow."""
        while queue:
            best = None
            for size in range(1, len(queue) + 1):
                chunk = queue[:size]
                for room in self.plan.rooms:
                    if sum(u.beds for u in chunk) > self._free(room) or not all(u.allows(room) for u in chunk):
                        continue
                    together = self._occupants(room).union(*(u.beds_of.keys() for u in chunk))
                    staying = sum(self._was_in(u, room) for u in chunk)  # so that fewer people move
                    score = (-sum(u.links_with(together) for u in chunk), -size, -staying, self._fill_key(room))
                    if best is None or score < best[0]:
                        best = (score, chunk, room)
            if best:
                for unit in best[1]:
                    self._sit(unit, best[2])
                queue = queue[len(best[1]):]
            else:
                unit = queue.pop(0)
                if unit.needs_access:
                    self._make_way(unit)

    def _was_in(self, unit: Unit, room: Room) -> int:
        return sum(1 for member_id in unit.beds_of
                   if member_id in self.previous and self.previous[member_id].room == room.name)

    # ----- accessible needs ----------------------------------------------------------------

    def _make_way(self, unit: Unit) -> None:
        """Move people who do not need an accessible room out of one, fewest beds moved first."""
        # A booking with a guest moves nobody unless some room has beds enough for it.
        if unit.has_guest and all(self._free(room) < unit.beds for room in self.plan.rooms):
            return
        best = None
        for room in sorted((r for r in self.plan.rooms if r.accessible), key=self._fill_key):
            short = unit.beds - self._free(room)
            movable = [u for u in self.units
                       if u.placed is None and not u.needs_access and self._room_of(u) == room]
            others = [r for r in self.plan.rooms if r != room]
            if short > sum(self._free(r) for r in others):
                continue
            for size in range(1, min(len(movable), short) + 1):
                for leaving in combinations(movable, size):
                    moved = sum(u.beds for u in leaving)
                    if moved < short or (best and moved >= best[0]):
                        continue
                    homes = self._rehouse(list(leaving), others)
                    if homes is not None:
                        best = (moved, room, homes)
        if best:
            _, room, homes = best
            for other, new_room in homes:
                self._sit(other, new_room)
            self._sit(unit, room)

    def _rehouse(self, units: list[Unit], rooms: list[Room]) -> list[tuple[Unit, Room]] | None:
        """A bed elsewhere for every one of these units, or None. Leaves the plan as it was."""
        if not units:
            return []
        unit, rest = units[0], units[1:]
        old = self._room_of(unit)
        for room in sorted(rooms, key=lambda r: (-unit.links_with(self._occupants(r)), self._fill_key(r))):
            if unit.beds > self._free(room):
                continue
            self._sit(unit, room)
            found = self._rehouse(rest, rooms)
            self._sit(unit, old)
            if found is not None:
                return [(unit, room), *found]
        return None

    # ----- a change of wishes --------------------------------------------------------------

    def bring_together(self, member_id: int) -> None:
        unit = next((u for u in self.units if member_id in u.beds_of), None)
        if unit is None:
            return
        for other in [u for u in self.units if u is not unit and unit.mates & u.beds_of.keys()]:
            mine, theirs = self._room_of(unit), self._room_of(other)
            if mine is None or theirs is None or mine == theirs:
                continue
            if self._move_beside(unit, theirs) or self._move_beside(other, mine):
                continue
            self._move_both(unit, other)

    def _can_move(self, unit: Unit, room: Room) -> bool:
        return unit.placed is None and unit.allows(room) and unit.beds <= self._free(room)

    def _links_in(self, unit: Unit, room: Room) -> int:
        return unit.links_with(self._occupants(room))

    def _move_beside(self, unit: Unit, room: Room) -> bool:
        if not self._can_move(unit, room) or self._links_in(unit, room) <= self._links_in(unit, self._room_of(unit)):
            return False
        self._sit(unit, room)
        return True

    def _move_both(self, one: Unit, two: Unit) -> None:
        """Into a third room, if neither is already beside someone they named."""
        if self._links_in(one, self._room_of(one)) or self._links_in(two, self._room_of(two)):
            return
        for room in sorted(self.plan.rooms, key=self._fill_key):
            if (room not in (self._room_of(one), self._room_of(two)) and one.beds + two.beds <= self._free(room)
                    and self._can_move(one, room) and self._can_move(two, room)):
                self._sit(one, room)
                self._sit(two, room)
                return

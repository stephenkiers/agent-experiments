"""Who sleeps where: the sorting itself. No records, mail or clock here.

What wins when things clash, strongest first:

1. A room never holds more people than it has beds.
2. An organiser's own placement (`locked`).
3. People who must stay together share a room, or none of them has a bed.
4. Someone who needs an accessible room is in one, or has no bed.
5. Beds go to those who got their place on the trip first.
6. People who asked for each other share a room.
7. How rooms are filled: in order, or spread out.

There are two ways to sort. A *draft* (`draft_plan`) starts afresh, for before anyone has been told.
A *settled* plan (`settled_plan`) keeps everyone where they are and only seats those without a bed.
The one thing that moves a settled person for someone else's sake is an accessible need, and even
then nobody is left without a bed to make room.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations


@dataclass(frozen=True)
class Room:
    name: str
    beds: int
    accessible: bool


@dataclass(frozen=True)
class Sleeper:
    """A member with a place on the trip; with a guest they take two beds, always in one room."""

    id: int
    seats: int
    needs_accessible: bool


@dataclass(frozen=True)
class Unit:
    """People seated in one go: one sleeper, or those of a must-stay-together group not placed by hand."""

    members: tuple[int, ...]
    seats: int
    needs_accessible: bool
    priority: int
    anchors: frozenset[str]     # rooms where the rest of the group has been placed by hand


class Plan:
    """A plan being built: `beds` maps member to room name."""

    def __init__(self, rooms: list[Room], sleepers: list[Sleeper], mutual: set[frozenset[int]],
                 groups: list[list[int]], locked: dict[int, str], spread: bool):
        """`sleepers` come in the order they got their place; `locked` must fit the rooms."""
        self.rooms = {room.name: room for room in rooms}
        self.order = {room.name: index for index, room in enumerate(rooms)}
        self.seats = {sleeper.id: sleeper.seats for sleeper in sleepers}
        self.spread = spread
        self.locked = dict(locked)
        self.beds: dict[int, str] = dict(locked)
        self.friends: dict[int, set[int]] = {sleeper.id: set() for sleeper in sleepers}
        for pair in mutual:
            first, second = tuple(pair)
            if first in self.friends and second in self.friends:
                self.friends[first].add(second)
                self.friends[second].add(first)
        self.units = self._make_units(sleepers, groups)

    def _make_units(self, sleepers: list[Sleeper], groups: list[list[int]]) -> list[Unit]:
        group_of = {member: index for index, group in enumerate(groups) for member in group}
        gathered: dict[object, list[tuple[int, Sleeper]]] = {}
        for priority, sleeper in enumerate(sleepers):
            key = ("group", group_of[sleeper.id]) if sleeper.id in group_of else ("single", sleeper.id)
            gathered.setdefault(key, []).append((priority, sleeper))
        units = []
        for together in gathered.values():
            free = [(priority, sleeper) for priority, sleeper in together if sleeper.id not in self.locked]
            if not free:
                continue
            units.append(Unit(
                members=tuple(sleeper.id for _, sleeper in free),
                seats=sum(sleeper.seats for _, sleeper in free),
                needs_accessible=any(sleeper.needs_accessible for _, sleeper in free),
                priority=together[0][0],
                anchors=frozenset(self.locked[s.id] for _, s in together if s.id in self.locked),
            ))
        return sorted(units, key=lambda unit: unit.priority)

    # ----- looking at the plan ------------------------------------------------------------------

    def free(self, room: str) -> int:
        return self.rooms[room].beds - sum(self.seats[m] for m, where in self.beds.items() if where == room)

    def allows(self, unit: Unit, room: str) -> bool:
        if unit.anchors and room not in unit.anchors:
            return False
        return self.rooms[room].accessible or not unit.needs_accessible

    def is_seated(self, unit: Unit) -> bool:
        return all(member in self.beds for member in unit.members)

    def pairs_together(self) -> int:
        return sum(1 for member, friends in self.friends.items() for friend in friends
                   if member < friend and member in self.beds and self.beds[member] == self.beds.get(friend))

    def _friends_in(self, members: tuple[int, ...], room: str) -> int:
        return sum(1 for member in members for friend in self.friends[member]
                   if friend not in members and self.beds.get(friend) == room)

    def _linked(self, first: Unit, second: Unit) -> bool:
        return any(friend in second.members for member in first.members for friend in self.friends[member])

    def clusters(self, units: list[Unit]) -> list[list[Unit]]:
        """Units joined, directly or through others, by people who asked for each other."""
        left = list(units)
        found = []
        while left:
            cluster = [left.pop(0)]
            for unit in cluster:  # grows while we walk it
                joined = [other for other in left if self._linked(unit, other)]
                cluster.extend(joined)
                left = [other for other in left if other not in joined]
            found.append(cluster)
        return found

    # ----- seating ------------------------------------------------------------------------------

    def put(self, members: tuple[int, ...], room: str) -> None:
        for member in members:
            self.beds[member] = room

    def lift(self, members: tuple[int, ...]) -> None:
        for member in members:
            self.beds.pop(member, None)

    def _best_room(self, members: tuple[int, ...], candidates: list[str]) -> str:
        def preference(room: str) -> tuple:
            emptiest_first = -self.free(room) if self.spread else 0
            return (-self._friends_in(members, room), emptiest_first, self.order[room])

        return min(candidates, key=preference)

    def seat_cluster(self, cluster: list[Unit]) -> None:
        """The whole cluster in one room if there is one; otherwise unit by unit, friends following."""
        members = tuple(member for unit in cluster for member in unit.members)
        seats = sum(unit.seats for unit in cluster)
        whole = [room for room in self.rooms
                 if self.free(room) >= seats and all(self.allows(unit, room) for unit in cluster)]
        if whole:
            self.put(members, self._best_room(members, whole))
            return
        waiting = sorted(cluster, key=lambda unit: (not unit.needs_accessible, unit.priority))
        while waiting:
            unit = max(waiting, key=lambda u: (u.needs_accessible,
                                               sum(self._friends_in(u.members, room) for room in self.rooms)))
            waiting.remove(unit)
            self.seat(unit)

    def seat(self, unit: Unit) -> None:
        candidates = [room for room in self.rooms if self.allows(unit, room) and self.free(room) >= unit.seats]
        if candidates:
            self.put(unit.members, self._best_room(unit.members, candidates))
        elif unit.needs_accessible:
            self._make_way(unit)

    def _make_way(self, unit: Unit) -> None:
        """Move others out of an accessible room, but only if every one of them gets another bed."""
        options = []
        for room in self.rooms:
            if not self.allows(unit, room):
                continue
            short = unit.seats - self.free(room)
            movable = [other for other in self.units
                       if other != unit and self.is_seated(other) and not other.anchors
                       and all(self.beds[member] == room for member in other.members)]
            for count in range(1, min(short, len(movable)) + 1):
                for leaving in combinations(movable, count):
                    if sum(other.seats for other in leaving) >= short:
                        options.append((self._cost_of_moving(leaving, room), self.order[room], room, leaving))
        before = dict(self.beds)
        for _, _, room, leaving in sorted(options, key=lambda option: option[:2]):
            for other in leaving:
                self.lift(other.members)
            self.put(unit.members, room)
            if sum(self.free(name) for name in self.rooms) < sum(other.seats for other in leaving):
                self.beds = dict(before)
                continue
            if self._rehouse(sorted(leaving, key=lambda other: -other.seats)):
                return
            self.beds = dict(before)

    def _cost_of_moving(self, leaving: tuple[Unit, ...], room: str) -> tuple:
        """Least harm first: nobody else who needs the room, fewest wishes broken, fewest people."""
        gone = {member for unit in leaving for member in unit.members}
        broken = sum(1 for member in gone for friend in self.friends[member]
                     if friend not in gone and self.beds.get(friend) == room)
        return (sum(unit.needs_accessible for unit in leaving), broken,
                sum(unit.seats for unit in leaving), -max(unit.priority for unit in leaving))

    def _rehouse(self, units: list[Unit]) -> bool:
        if not units:
            return True
        unit, rest = units[0], units[1:]
        candidates = [room for room in self.rooms if self.allows(unit, room) and self.free(room) >= unit.seats]
        while candidates:
            room = self._best_room(unit.members, candidates)
            candidates.remove(room)
            self.put(unit.members, room)
            if self._rehouse(rest):
                return True
            self.lift(unit.members)
        return False

    # ----- improving a draft --------------------------------------------------------------------

    def improve(self) -> None:
        """Move or swap units while that brings more people who asked for each other together."""
        while any(self._try_change(unit) for unit in self.units
                  if self.is_seated(unit) and any(self.friends[m] for m in unit.members)):
            pass

    def _try_change(self, unit: Unit) -> bool:
        score = self.pairs_together()
        before = dict(self.beds)
        here = self.beds[unit.members[0]]
        for room in self.rooms:
            if room == here or not self.allows(unit, room):
                continue
            self.lift(unit.members)
            if self.free(room) >= unit.seats:
                self.put(unit.members, room)
                if self.pairs_together() > score:
                    return True
            self.beds = dict(before)
            for other in self.units:
                if not (self.is_seated(other) and self.beds[other.members[0]] == room and self.allows(other, here)):
                    continue
                self.lift(unit.members)
                self.lift(other.members)
                if self.free(room) >= unit.seats and self.free(here) >= other.seats:
                    self.put(unit.members, room)
                    self.put(other.members, here)
                    if self.pairs_together() > score:
                        return True
                self.beds = dict(before)
        return False


# ----- the two ways to sort ----------------------------------------------------------------------

def draft_plan(rooms: list[Room], sleepers: list[Sleeper], mutual: set[frozenset[int]],
               groups: list[list[int]], locked: dict[int, str], spread: bool) -> dict[int, str]:
    """Sort everyone afresh. A few orders of seating are tried and the best result kept."""
    def fresh() -> Plan:
        return Plan(rooms, sleepers, mutual, groups, locked, spread)

    first = fresh()
    due_a_bed = _due_a_bed(first)

    def big_first(cluster: list[Unit]) -> tuple:
        return (not any(u.needs_accessible for u in cluster), -sum(u.seats for u in cluster),
                min(u.priority for u in cluster))

    orders = [
        sorted(first.clusters(due_a_bed), key=big_first),
        [[unit] for unit in sorted(due_a_bed, key=lambda unit: big_first([unit]))],
        [[unit] for unit in due_a_bed],
    ]
    best, best_score = first, None
    for order in orders:
        plan = fresh()
        for cluster in order:
            plan.seat_cluster(cluster)
        for unit in plan.units:
            if not plan.is_seated(unit):
                plan.seat(unit)
        plan.improve()
        score = ([plan.is_seated(unit) for unit in plan.units], plan.pairs_together())
        if best_score is None or score > best_score:
            best, best_score = plan, score
    return best.beds


def _due_a_bed(plan: Plan) -> list[Unit]:
    """Going by who got their place first, the units there are beds for."""
    spare = sum(plan.free(room) for room in plan.rooms)
    spare_accessible = sum(plan.free(room.name) for room in plan.rooms.values() if room.accessible)
    due = []
    for unit in plan.units:
        fits_somewhere = any(plan.allows(unit, room) and plan.free(room) >= unit.seats for room in plan.rooms)
        if not fits_somewhere or unit.seats > spare:
            continue
        if unit.needs_accessible:
            if unit.seats > spare_accessible:
                continue
            spare_accessible -= unit.seats
        spare -= unit.seats
        due.append(unit)
    return due


def settled_plan(rooms: list[Room], sleepers: list[Sleeper], mutual: set[frozenset[int]],
                 groups: list[list[int]], locked: dict[int, str], spread: bool,
                 current: dict[int, tuple[str, int]]) -> dict[int, str]:
    """Keep people where they are (`current` maps member to room and beds held) and seat the rest."""
    plan = Plan(rooms, sleepers, mutual, groups, locked, spread)
    # Those whose booking has not grown keep their beds first, so nobody is moved for a new guest.
    staying = sorted((s for s in sleepers if s.id in current and s.id not in locked),
                     key=lambda s: s.seats > current[s.id][1])
    for sleeper in staying:
        room = current[sleeper.id][0]
        if room in plan.rooms and plan.free(room) >= sleeper.seats:
            plan.beds[sleeper.id] = room

    for unit in plan.units:
        _check_stayers(plan, unit)
    unseated = [unit for unit in plan.units if not plan.is_seated(unit)]
    for cluster in sorted(plan.clusters(unseated),
                          key=lambda c: (not any(u.needs_accessible for u in c), min(u.priority for u in c))):
        plan.seat_cluster(cluster)
    return plan.beds


def _check_stayers(plan: Plan, unit: Unit) -> None:
    """A unit that is split, or where it may not be, is brought together or loses its beds."""
    held = [plan.beds[member] for member in unit.members if member in plan.beds]
    if not held:
        return
    if len(held) == len(unit.members) and len(set(held)) == 1 and plan.allows(unit, held[0]):
        return
    plan.lift(unit.members)
    candidates = [room for room in plan.rooms if plan.allows(unit, room) and plan.free(room) >= unit.seats]
    if candidates:
        plan.put(unit.members, min(candidates, key=lambda room: (-held.count(room), plan.order[room])))

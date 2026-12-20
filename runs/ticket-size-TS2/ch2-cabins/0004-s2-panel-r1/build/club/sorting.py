"""Who sleeps where: pure arithmetic on rooms and people, with no records, clock or mail.

A *unit* is whoever must share a room: one member (two beds with a guest), or a group the
organiser keeps together. A unit is never split.

`sort_afresh` is for a plan nobody has been told about. `keep_and_fill` is for afterwards, when
people stay put. In both:

- a unit needing a step-free room only ever goes into an accessible one;
- when beds run short, whoever signed up last goes without;
- mutual bunkmates together matters more than how the rooms get filled.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

IN_ORDER = "in_order"   # fill rooms in the order the organiser listed them
SPREAD = "spread"       # fill rooms evenly
FILL_RULES = (IN_ORDER, SPREAD)

SEARCH_LIMIT = 50_000


@dataclass(frozen=True)
class Room:
    name: str
    beds: int
    accessible: bool = False


@dataclass(frozen=True)
class Unit:
    members: tuple[int, ...]   # in sign-up order
    size: int                  # beds needed
    step_free: bool = False


class Sorter:
    """Units are referred to by their place in `units`, which is in sign-up order; rooms likewise.
    An arrangement is a dict of unit number to room number; a unit left out has no bed."""

    def __init__(self, rooms: list[Room], units: list[Unit], pairs: set[frozenset], fill: str):
        self.rooms = rooms
        self.units = units
        self.fill = fill
        owner = {member: number for number, unit in enumerate(units) for member in unit.members}
        self.links: dict[int, dict[int, int]] = {number: {} for number in range(len(units))}
        for pair in pairs:
            first, second = (owner.get(member) for member in pair)
            if first is None or second is None or first == second:
                continue
            self.links[first][second] = self.links[first].get(second, 0) + 1
            self.links[second][first] = self.links[second].get(first, 0) + 1

    # ----- basics -----------------------------------------------------------------------------

    def allows(self, unit: int, room: int) -> bool:
        return self.rooms[room].accessible or not self.units[unit].step_free

    def free_beds(self, arrangement: dict[int, int]) -> list[int]:
        free = [room.beds for room in self.rooms]
        for unit, room in arrangement.items():
            free[room] -= self.units[unit].size
        return free

    def _fits(self, unit: int, room: int, free: list[int]) -> bool:
        return self.allows(unit, room) and self.units[unit].size <= free[room]

    def _mates_in(self, unit: int, room: int, arrangement: dict[int, int]) -> int:
        return sum(count for other, count in self.links[unit].items() if arrangement.get(other) == room)

    def _preference(self, room: int, free: list[int]) -> tuple:
        """Smaller is better: which room the fill rule would use next."""
        if self.fill == SPREAD:
            return (self.rooms[room].beds - free[room], room)
        return (room,)

    def score(self, arrangement: dict[int, int]) -> tuple[int, int]:
        """Bigger is better: pairs kept first, then the fill rule."""
        kept = sum(self._mates_in(unit, room, arrangement) for unit, room in arrangement.items()) // 2
        if self.fill == SPREAD:
            free = self.free_beds(arrangement)
            filling = -sum((room.beds - free[number]) ** 2 for number, room in enumerate(self.rooms))
        else:
            filling = -sum(room * self.units[unit].size for unit, room in arrangement.items())
        return kept, filling

    # ----- a plan nobody has seen yet ----------------------------------------------------------

    def sort_afresh(self, pinned: dict[int, int]) -> dict[int, int]:
        fixed: dict[int, int] = {}
        for unit, room in pinned.items():
            if self.units[unit].size <= self.free_beds(fixed)[room]:
                fixed[unit] = room
        admitted: list[int] = []
        packing: dict[int, int] = {}
        for unit in range(len(self.units)):   # sign-up order, so the last go without
            if unit in pinned:
                continue
            free = self.free_beds({**fixed, **packing})
            spare = next((room for room in range(len(self.rooms)) if self._fits(unit, room, free)), None)
            if spare is None:   # only now is it worth shuffling everyone to make it fit
                found = self._pack(admitted + [unit], self.free_beds(fixed))
            else:
                found = {**packing, unit: spare}
            if found is not None:
                admitted.append(unit)
                packing = found
        starts = [{**fixed, **packing}]
        clustered = self._by_cluster(admitted, fixed)
        if clustered is not None:
            starts.append(clustered)
        improved = [self._improve(start, set(fixed)) for start in starts]
        return max(reversed(improved), key=self.score)

    def _pack(self, units: list[int], free: list[int]) -> dict[int, int] | None:
        """A room for every one of `units`, or None if they cannot all be fitted in."""
        order = sorted(units, key=lambda unit: (not self.units[unit].step_free, -self.units[unit].size, unit))
        free = list(free)
        found: dict[int, int] = {}
        failed: set[tuple] = set()
        steps = 0

        def place(position: int) -> bool:
            nonlocal steps
            if position == len(order):
                return True
            state = (position, tuple(sorted((room.accessible, free[n]) for n, room in enumerate(self.rooms))))
            steps += 1
            if state in failed or steps > SEARCH_LIMIT:
                return False
            unit = order[position]
            tried = set()
            for room in sorted(range(len(self.rooms)), key=lambda n: self._preference(n, free)):
                kind = (self.rooms[room].accessible, free[room])
                if kind in tried or not self._fits(unit, room, free):
                    continue
                tried.add(kind)
                free[room] -= self.units[unit].size
                found[unit] = room
                if place(position + 1):
                    return True
                free[room] += self.units[unit].size
                del found[unit]
            failed.add(state)
            return False

        return found if place(0) else None

    def _by_cluster(self, units: list[int], fixed: dict[int, int]) -> dict[int, int] | None:
        """Lay out friends next to each other: often a better starting point than plain packing."""
        wanted, seen, clusters = set(units), set(), []
        for first in units:
            if first in seen:
                continue
            seen.add(first)
            cluster = [first]
            for unit in cluster:   # grows as it is read
                for other in sorted(self.links[unit]):
                    if other in wanted and other not in seen:
                        seen.add(other)
                        cluster.append(other)
            clusters.append(cluster)
        clusters.sort(key=lambda c: (not any(self.units[u].step_free for u in c), -len(c), c[0]))
        arrangement = dict(fixed)
        for cluster in clusters:
            waiting = sum(self.units[unit].size for unit in cluster)
            for unit in cluster:
                free = self.free_beds(arrangement)
                options = [room for room in range(len(self.rooms)) if self._fits(unit, room, free)]
                if not options:
                    return None
                arrangement[unit] = min(options, key=lambda room: (
                    -self._mates_in(unit, room, arrangement), free[room] < waiting,
                    self.rooms[room].accessible and not self.units[unit].step_free,
                    self._preference(room, free)))
                waiting -= self.units[unit].size
        return arrangement

    def _improve(self, arrangement: dict[int, int], fixed: set[int]) -> dict[int, int]:
        """Move or swap one or two units between two rooms for as long as that helps."""
        while True:
            better = self._first_better(arrangement, fixed)
            if better is None:
                return arrangement
            arrangement = better

    def _first_better(self, arrangement: dict[int, int], fixed: set[int]) -> dict | None:
        movable = [[u for u, r in arrangement.items() if r == room and u not in fixed]
                   for room in range(len(self.rooms))]
        free = self.free_beds(arrangement)
        for one, two in combinations(range(len(self.rooms)), 2):
            for leaving_one in _up_to_two(movable[one]):
                for leaving_two in _up_to_two(movable[two]):
                    shift = (sum(self.units[u].size for u in leaving_one)
                             - sum(self.units[u].size for u in leaving_two))
                    if free[one] + shift < 0 or free[two] - shift < 0:
                        continue
                    if not (all(self.allows(u, two) for u in leaving_one)
                            and all(self.allows(u, one) for u in leaving_two)):
                        continue
                    moves = {**{u: two for u in leaving_one}, **{u: one for u in leaving_two}}
                    if self._gain(arrangement, free, moves, one, two, shift) > (0, 0):
                        return {**arrangement, **moves}
        return None

    def _gain(self, arrangement: dict[int, int], free: list[int], moves: dict[int, int],
              one: int, two: int, shift: int) -> tuple[int, int]:
        """How `score` would change if `shift` beds' worth of people went from room one to two."""
        kept = 0
        for unit, room in moves.items():
            for other, count in self.links[unit].items():
                if other in moves and other < unit:
                    continue   # counted from the other side
                before = arrangement.get(other)
                after = moves.get(other, before)
                kept += count * ((after == room) - (before == arrangement[unit]))
        if self.fill == SPREAD:
            first = self.rooms[one].beds - free[one]
            second = self.rooms[two].beds - free[two]
            filling = first ** 2 + second ** 2 - (first - shift) ** 2 - (second + shift) ** 2
        else:
            filling = (one - two) * shift
        return kept, filling

    # ----- after people have been told ---------------------------------------------------------

    def keep_and_fill(self, held: dict[int, int], grown: set[int], pinned: dict[int, int],
                      leaning: dict[int, int]) -> dict[int, int]:
        """Leave people where they are and find beds for the rest.

        `held` is where whole units sleep now, `grown` those now needing more beds than they have,
        `leaning` where most of a unit not all in one room was sleeping.
        """
        arrangement: dict[int, int] = {}
        for unit, room in pinned.items():
            if self.units[unit].size <= self.free_beds(arrangement)[room]:
                arrangement[unit] = room
        for unit in sorted(held, key=lambda u: (u in grown, u)):
            if unit not in pinned and self._fits(unit, held[unit], self.free_beds(arrangement)):
                arrangement[unit] = held[unit]
        # Whoever had a bed gets first claim on another; then sign-up order.
        by_claim = sorted(range(len(self.units)), key=lambda u: (u not in held and u not in leaning, u))
        for unit in by_claim:
            if unit in arrangement or unit in pinned:
                continue
            free = self.free_beds(arrangement)
            options = [room for room in range(len(self.rooms)) if self._fits(unit, room, free)]
            if options:
                arrangement[unit] = min(options, key=lambda room: (
                    -self._mates_in(unit, room, arrangement), room != leaning.get(unit),
                    self._preference(room, free)))
            elif self.units[unit].step_free:
                arrangement = self._make_step_free_space(unit, arrangement, set(pinned)) or arrangement
        return arrangement

    def _make_step_free_space(self, unit: int, arrangement: dict[int, int],
                              fixed: set[int]) -> dict[int, int] | None:
        """Move as few people as possible who can manage stairs, all of them to another bed."""
        for count in (1, 2, 3):
            choices = []
            for room in range(len(self.rooms)):
                if not self.rooms[room].accessible:
                    continue
                movable = [u for u, r in arrangement.items()
                           if r == room and u not in fixed and not self.units[u].step_free]
                for movers in combinations(sorted(movable, reverse=True), count):
                    changed = {u: r for u, r in arrangement.items() if u not in movers}
                    if self.units[unit].size > self.free_beds(changed)[room]:
                        continue
                    changed[unit] = room
                    homes = self._pack(list(movers), self.free_beds(changed))
                    if homes is not None:
                        choices.append({**changed, **homes})
            if choices:
                return max(choices, key=self.score)
        return None


def _up_to_two(units: list[int]):
    for count in (0, 1, 2):
        yield from combinations(units, count)

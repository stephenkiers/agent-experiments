"""Sorting people into beds: pure functions over rooms and units, with no club records or mail.

A *unit* is what goes into one room as a whole: a booking (with its guest), or several bookings the
organiser says belong together. Sorting only ever adds units to beds that are free; the one
exception is `make_way`, for someone who cannot manage stairs.

Choices are compared in this order: more people who cannot manage stairs housed, more beds filled,
more mutual wishes met, earlier sign-ups first, and accessible beds left free for those who need them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations

SEARCH_LIMIT = 20_000      # choices tried before settling for the best found so far
EVICTION_LIMIT = 2_000     # ways of clearing one room tried before giving up


@dataclass
class Unit:
    members: tuple[int, ...]
    seats: int
    stairs_free: bool = False                 # must have an accessible room
    only_rooms: frozenset[str] | None = None  # set when the organiser has placed someone in the unit
    priority: int = 0                         # larger for those who signed up earlier


@dataclass
class Space:
    """A room as it stands: its free beds and who is already in it."""

    name: str
    free: int
    accessible: bool
    occupants: set[int] = field(default_factory=set)

    def allows(self, unit: Unit) -> bool:
        if unit.seats > self.free:
            return False
        if unit.stairs_free and not self.accessible:
            return False
        return unit.only_rooms is None or self.name in unit.only_rooms


def links(members, others, friends: dict[int, set[int]]) -> int:
    """How many mutual wishes join these two sets of people."""
    return sum(1 for member in members for friend in friends.get(member, ()) if friend in others)


def assign(spaces: list[Space], units: list[Unit], friends: dict[int, set[int]]) -> list[str | None]:
    """The best room (or none) for each unit, in the order given. `spaces` is not changed."""
    spaces = [Space(s.name, s.free, s.accessible, set(s.occupants)) for s in spaces]
    if not any(space.allows(unit) for space in spaces for unit in units):
        return [None] * len(units)
    order, group_of = _search_order(units, friends)
    remaining = _still_to_gain(units, order, friends)
    chosen: list[str | None] = [None] * len(units)
    best: list = [None, list(chosen)]
    tried = 0

    def search(step: int, score: tuple[int, ...]) -> None:
        nonlocal tried
        free = sum(space.free for space in spaces)
        hoped = remaining[step]
        ceiling = (score[0] + hoped[0], score[1] + min(hoped[1], free), score[2] + hoped[2],
                   score[3] + hoped[3], score[4])
        if best[0] is not None and (ceiling <= best[0] or tried >= SEARCH_LIMIT):
            return
        tried += 1
        if step == len(order):
            best[0], best[1] = score, list(chosen)
            return
        index = order[step]
        unit = units[index]
        later = [units[i] for i in order[step + 1:] if group_of[i] == group_of[index]]
        wanted = unit.seats + sum(other.seats for other in later)

        def preference(space: Space) -> tuple:
            return (-links(unit.members, space.occupants, friends),
                    space.accessible and not unit.stairs_free,
                    space.free < wanted,      # rather a room with space for the friends still to come
                    space.free)

        seen_empty = set()
        for space in sorted(filter(lambda s: s.allows(unit), spaces), key=preference):
            if not space.occupants and unit.only_rooms is None:
                alike = (space.free, space.accessible)
                if alike in seen_empty:
                    continue                  # identical empty rooms give identical results
                seen_empty.add(alike)
            gained = (unit.seats if unit.stairs_free else 0, unit.seats,
                      links(unit.members, space.occupants, friends), unit.priority,
                      -unit.seats if space.accessible and not unit.stairs_free else 0)
            space.free -= unit.seats
            space.occupants.update(unit.members)
            chosen[index] = space.name
            search(step + 1, tuple(a + b for a, b in zip(score, gained)))
            space.free += unit.seats
            space.occupants.difference_update(unit.members)
            chosen[index] = None
        search(step + 1, score)               # or leave this unit without a bed

    search(0, (0, 0, 0, 0, 0))
    return best[1]


def make_way(unit: Unit, spaces: list[Space], movable: dict[str, list[Unit]],
             friends: dict[int, set[int]]) -> tuple[str, list[tuple[Unit, str]]] | None:
    """Free an accessible room for `unit` by moving others to free beds elsewhere.

    `movable` lists, per room, the units that may be moved out. Nobody is ever left without a bed.
    Returns the room and where each moved unit goes, moving as few people as possible; or None.
    """
    best = None
    for room in spaces:
        if not room.accessible or (unit.only_rooms is not None and room.name not in unit.only_rooms):
            continue
        need = unit.seats - room.free
        others = [space for space in spaces if space.name != room.name]
        candidates = movable.get(room.name, [])
        if need <= 0 or sum(c.seats for c in candidates) < need or sum(s.free for s in others) < need:
            continue
        tried = 0
        for count in range(1, len(candidates) + 1):
            for leaving in combinations(candidates, count):
                tried += 1
                if tried > EVICTION_LIMIT:
                    break
                if sum(c.seats for c in leaving) < need:
                    continue
                targets = assign(others, list(leaving), friends)
                if None in targets:
                    continue
                staying = room.occupants - {m for c in leaving for m in c.members}
                split = sum(links(c.members, staying, friends) for c in leaving)
                cost = (sum(c.seats for c in leaving), split, -sum(c.seats for c in leaving if c.priority))
                if best is None or cost < best[0]:
                    best = (cost, room.name, list(zip(leaving, targets)))
    return (best[1], best[2]) if best else None


def _search_order(units: list[Unit], friends: dict[int, set[int]]) -> tuple[list[int], list[int]]:
    """Units who cannot manage stairs first, then the largest groups of friends, each walked from
    its loosest end so that a group too big for one room splits without stranding anyone."""
    joined = [{j for j, other in enumerate(units) if i != j and links(unit.members, other.members, friends)}
              for i, unit in enumerate(units)]
    group_of = [-1] * len(units)
    groups: list[list[int]] = []
    for start in sorted(range(len(units)), key=lambda i: (len(joined[i]), -units[i].priority)):
        if group_of[start] >= 0:
            continue
        group_of[start] = len(groups)
        group = [start]
        for index in group:                    # grows as we go: breadth first
            for near in sorted(joined[index], key=lambda i: (len(joined[i]), -units[i].priority)):
                if group_of[near] < 0:
                    group_of[near] = len(groups)
                    group.append(near)
        groups.append(group)

    def weight(group: list[int]) -> tuple:
        return (not any(units[i].stairs_free for i in group), -sum(units[i].seats for i in group),
                -max(units[i].priority for i in group))

    order = [index for group in sorted(groups, key=weight) for index in group]
    order.sort(key=lambda i: not units[i].stairs_free)
    return order, group_of


def _still_to_gain(units: list[Unit], order: list[int], friends: dict[int, set[int]]) -> list[tuple]:
    """For each step of the search, the most the units from there on could add to the score."""
    totals = [(0, 0, 0, 0)]
    for index in reversed(order):
        unit = units[index]
        stairs, seats, wishes, priority = totals[-1]
        possible = sum(len(friends.get(member, ())) for member in unit.members)
        totals.append((stairs + (unit.seats if unit.stairs_free else 0), seats + unit.seats,
                       wishes + possible, priority + unit.priority))
    return totals[::-1]

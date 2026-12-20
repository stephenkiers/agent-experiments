"""Sorting people into rooms. Pure: it knows nothing of trips, mail or storage.

A *party* is everyone on one booking (a member, perhaps with a guest); it is never split between
rooms. Among the plans it looks at, `sort_into_rooms` prefers, in this order:

1. nobody who had a room losing it;
2. as many people in beds as possible;
3. as many wishes met as possible (two who ask for each other count twice);
4. as few parties moved from the room they were in as possible.

A pinned party (placed by an organiser) stays in its room. The search improves a few starting
plans by moving and swapping parties. It is not exhaustive, but it is repeatable.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Iterator


@dataclass(frozen=True)
class Party:
    member_id: int
    size: int
    wants: frozenset[int] = frozenset()
    current: str | None = None   # the room they are in now
    pinned: bool = False         # an organiser put them in `current`


Plan = dict[int, str]            # member_id -> room name; absent means no bed


@lru_cache(maxsize=128)
def sort_into_rooms(rooms: tuple[tuple[str, int], ...], parties: tuple[Party, ...]) -> tuple[tuple[int, str], ...]:
    """`rooms` is (name, beds) pairs; `parties` come in sign-up order. Do not alter the inputs."""
    sorter = _Sorter(dict(rooms), parties)
    starts = [sorter.from_current(), sorter.friends_together(), sorter.largest_first()]
    best = max((sorter.improve(plan) for plan in starts), key=sorter.score)  # ties: the earliest
    return tuple(best.items())


class _Sorter:
    def __init__(self, beds: dict[str, int], parties: tuple[Party, ...]):
        self.beds = beds
        self.parties = {party.member_id: party for party in parties}

    def free(self, plan: Plan, room: str) -> int:
        return self.beds[room] - sum(self.parties[who].size for who, where in plan.items() if where == room)

    def score(self, plan: Plan) -> tuple[int, int, int, int]:
        kept = placed = met = moved = 0
        for who, party in self.parties.items():
            room = plan.get(who)
            if party.current is not None and room != party.current:
                moved += 1
            if room is None:
                continue
            placed += party.size
            if party.current is not None:
                kept += party.size
            met += sum(1 for other in party.wants if plan.get(other) == room)
        return kept, placed, met, -moved

    # ----- starting plans ------------------------------------------------------------------------

    def _pinned(self) -> Plan:
        plan: Plan = {}
        for who, party in self.parties.items():
            if party.pinned and party.current in self.beds and self.free(plan, party.current) >= party.size:
                plan[who] = party.current
        return plan

    def _place(self, plan: Plan, who: int) -> None:
        """Put one party where it meets the most wishes; the first such room listed wins."""
        fitting = [room for room in self.beds if self.free(plan, room) >= self.parties[who].size]
        if fitting:
            plan[who] = max(fitting, key=lambda room: self.score({**plan, who: room})[2])

    def from_current(self) -> Plan:
        """Everyone stays put where they still fit; then the rest are added."""
        plan = self._pinned()
        for who, party in self.parties.items():
            if who not in plan and party.current in self.beds and self.free(plan, party.current) >= party.size:
                plan[who] = party.current
        for who in self.parties:
            if who not in plan:
                self._place(plan, who)
        return plan

    def friends_together(self) -> Plan:
        """Start afresh, seating each circle of friends in one room where there is space."""
        plan = self._pinned()
        for circle in sorted(self._circles(set(self.parties) - set(plan)), key=len, reverse=True):
            size = sum(self.parties[who].size for who in circle)
            roomy = [room for room in self.beds if self.free(plan, room) >= size]
            if roomy:
                room = min(roomy, key=lambda name: self.free(plan, name))
                plan.update({who: room for who in circle})
            else:
                for who in circle:
                    self._place(plan, who)
        return plan

    def largest_first(self) -> Plan:
        """Start afresh, biggest parties first, so that the most people get a bed."""
        plan = self._pinned()
        waiting = [who for who in self.parties if who not in plan]
        waiting.sort(key=lambda who: (self.parties[who].current is None, -self.parties[who].size))
        for who in waiting:
            self._place(plan, who)
        return plan

    def _circles(self, people: set[int]) -> list[list[int]]:
        """Groups joined by wishes, either way round; each in sign-up order."""
        links: dict[int, set[int]] = {who: set() for who in people}
        for who in people:
            for other in self.parties[who].wants & people:
                links[who].add(other)
                links[other].add(who)
        circles, seen = [], set()
        for start in self.parties:
            if start not in people or start in seen:
                continue
            circle, todo = [], [start]
            seen.add(start)
            while todo:
                who = todo.pop(0)
                circle.append(who)
                for other in sorted(links[who] - seen):
                    seen.add(other)
                    todo.append(other)
            circles.append(circle)
        return circles

    # ----- improving a plan ----------------------------------------------------------------------

    def improve(self, plan: Plan) -> Plan:
        best = self.score(plan)
        improved = True
        while improved:
            improved = False
            for candidate in self._neighbours(plan):
                score = self.score(candidate)
                if score > best:
                    plan, best, improved = candidate, score, True
                    break
        return plan

    def _neighbours(self, plan: Plan) -> Iterator[Plan]:
        """Plans one step away: a party moves, or changes places with one or two others."""
        movable = [who for who, party in self.parties.items() if not (party.pinned and who in plan)]
        movable.sort(key=lambda who: not self.parties[who].wants)  # whoever asked moves first
        for who in movable:
            size, here = self.parties[who].size, plan.get(who)
            for room in self.beds:
                if room != here and self.free(plan, room) >= size:
                    yield {**plan, who: room}
            for others in self._swap_partners(plan, movable, who):
                there = plan[others[0]]
                freed = sum(self.parties[other].size for other in others)
                if self.free(plan, there) + freed < size:
                    continue
                if here is not None and self.free(plan, here) + size < freed:
                    continue
                candidate = {**plan, who: there}
                for other in others:
                    if here is None:
                        del candidate[other]
                    else:
                        candidate[other] = here
                yield candidate

    def _swap_partners(self, plan: Plan, movable: list[int], who: int) -> Iterator[tuple[int, ...]]:
        elsewhere = [other for other in movable if other in plan and plan[other] != plan.get(who)]
        for other in elsewhere:
            yield (other,)
        if self.parties[who].size > 1:
            singles = [other for other in elsewhere if self.parties[other].size == 1]
            for index, first in enumerate(singles):
                for second in singles[index + 1:]:
                    if plan[first] == plan[second]:
                        yield first, second

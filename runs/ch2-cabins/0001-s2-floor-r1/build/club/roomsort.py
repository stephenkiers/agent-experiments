"""Sorting people into rooms. Pure arithmetic: no records, no clock, no mail.

A *party* is one booking: a member, perhaps with a guest, who always share a room. The best plan is
the one that, in this order of importance:

1. gives the most people a bed;
2. moves the fewest people who have already been told their room;
3. where beds run short, favours those who booked first;
4. meets the most wishes (a wish both ways counts twice);
5. changes the fewest rooms from the plan as it was.

Parties an organiser has put in a room stay there. Finding the very best plan is too slow to do
exactly, so this builds several starting plans and improves each by moving and swapping parties
until nothing helps. The same question always gets the same answer.
"""

from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Party:
    member_id: int
    seats: int
    wants: frozenset[int] = frozenset()     # members they would like to share with
    pinned: str | None = None               # put there by an organiser
    told: str | None = None                 # the room they were last told
    current: str | None = None              # the room in the plan as it stands


Plan = dict[int, str]  # member -> room name; no entry means no bed


def sort_into_rooms(parties: list[Party], rooms: dict[str, int], seed: int = 0) -> Plan:
    """`parties` in the order they booked; `rooms` is name -> beds. Pins must already fit."""
    return _Sorter(parties, rooms).best_plan(random.Random(seed))


class _Sorter:
    def __init__(self, parties: list[Party], rooms: dict[str, int]):
        self.parties = {party.member_id: party for party in parties}
        self.rooms = rooms
        self.rank = {party.member_id: len(parties) - place for place, party in enumerate(parties)}
        self.fixed = {p.member_id: p.pinned for p in parties if p.pinned is not None}
        self.movable = [p.member_id for p in parties if p.pinned is None]

    def best_plan(self, chance: random.Random) -> Plan:
        best: Plan = dict(self.fixed)
        for start in self._starting_plans(chance):
            plan = self._improve(start)
            if self._score(plan) > self._score(best):
                best = plan
        return best

    # ----- judging a plan --------------------------------------------------------------------------

    def _score(self, plan: Plan) -> tuple[int, int, int, int, int]:
        seated = moved = rank = met = changed = 0
        for member_id, party in self.parties.items():
            room = plan.get(member_id)
            if party.told is not None and room != party.told:
                moved += party.seats
            if room != party.current:
                changed += party.seats
            if room is None:
                continue
            seated += party.seats
            rank += self.rank[member_id]
            for wanted in party.wants:
                if plan.get(wanted) == room:
                    met += 1
        return seated, -moved, rank, met, -changed

    def _free(self, plan: Plan) -> dict[str, int]:
        free = dict(self.rooms)
        for member_id, room in plan.items():
            free[room] -= self.parties[member_id].seats
        return free

    # ----- starting plans --------------------------------------------------------------------------

    def _starting_plans(self, chance: random.Random):
        for remembered in ("current", "told"):
            yield self._fill(self._keeping(remembered), self._friends_together())
        yield self._fill(dict(self.fixed), self._friends_together())
        yield self._fill(dict(self.fixed), sorted(self.movable, key=lambda m: -self.parties[m].seats))
        # Fewer extra tries for a big party, which each take longer.
        for _ in range(max(1, min(12, 240 // (len(self.movable) + 1)))):
            order = list(self.movable)
            chance.shuffle(order)
            yield self._fill(dict(self.fixed), order)

    def _keeping(self, remembered: str) -> Plan:
        plan = dict(self.fixed)
        free = self._free(plan)
        for member_id in self.movable:
            party = self.parties[member_id]
            room = getattr(party, remembered)
            if room in free and free[room] >= party.seats:
                plan[member_id] = room
                free[room] -= party.seats
        return plan

    def _friends_together(self) -> list[int]:
        """Everyone, with each circle of friends side by side and the biggest circles first."""
        links: dict[int, set[int]] = {member_id: set() for member_id in self.parties}
        for member_id, party in self.parties.items():
            for wanted in party.wants:
                if wanted in links:
                    links[member_id].add(wanted)
                    links[wanted].add(member_id)
        seen: set[int] = set()
        circles = []
        for first in self.parties:
            if first in seen:
                continue
            circle = [first]
            seen.add(first)
            for member_id in circle:  # grows as we go
                for friend in sorted(links[member_id] - seen):
                    seen.add(friend)
                    circle.append(friend)
            circles.append(circle)
        circles.sort(key=len, reverse=True)
        return [m for circle in circles for m in circle if m not in self.fixed]

    def _fill(self, plan: Plan, order: list[int]) -> Plan:
        """Give each party without a bed the room with most friends in it, else the emptiest."""
        free = self._free(plan)
        for member_id in order:
            party = self.parties[member_id]
            if member_id in plan:
                continue
            fitting = [room for room, beds in free.items() if beds >= party.seats]
            if not fitting:
                continue
            def draw(room: str) -> tuple[int, int]:
                friends = sum((other in party.wants) + (member_id in self.parties[other].wants)
                              for other, theirs in plan.items() if theirs == room)
                return friends, free[room]
            chosen = max(fitting, key=draw)
            plan[member_id] = chosen
            free[chosen] -= party.seats
        return plan

    # ----- improving a plan ------------------------------------------------------------------------

    def _improve(self, plan: Plan) -> Plan:
        score = self._score(plan)
        improved = True
        while improved:
            improved = False
            for changes in self._changes(plan):
                trial = dict(plan)
                for member_id, room in changes.items():
                    if room is None:
                        trial.pop(member_id, None)
                    else:
                        trial[member_id] = room
                if min(self._free(trial).values(), default=0) < 0:
                    continue
                trial_score = self._score(trial)
                if trial_score > score:
                    plan, score, improved = trial, trial_score, True
                    break
        return plan

    def _changes(self, plan: Plan):
        """Small alterations worth trying, each as {member: new room or None}."""
        free = self._free(plan)
        for member_id in self.movable:
            for room, beds in free.items():
                if room != plan.get(member_id) and beds >= self.parties[member_id].seats:
                    yield {member_id: room}
        for index, one in enumerate(self.movable):
            for other in self.movable[index + 1:]:
                if plan.get(one) != plan.get(other):
                    yield {one: plan.get(other), other: plan.get(one)}
        singles = [m for m in self.movable if self.parties[m].seats == 1]
        for pair in self.movable:
            if self.parties[pair].seats != 2:
                continue
            for index, one in enumerate(singles):
                for two in singles[index + 1:]:
                    if plan.get(one) == plan.get(two) != plan.get(pair):
                        yield {pair: plan.get(one), one: plan.get(pair), two: plan.get(pair)}
        # Shift one single along to make room for someone who has no bed.
        for waiting in self.movable:
            if waiting in plan:
                continue
            for one in singles:
                if one not in plan:
                    continue
                for room, beds in free.items():
                    if beds >= 1 and room != plan[one]:
                        yield {one: room, waiting: plan[one]}

"""Who sleeps where: sorts the people going on one trip into its rooms.

The rules, strongest first:

1. A group the organiser keeps together is never split, and an organiser's placement holds.
2. Someone who needs an accessible room is only ever given one by the sorting, and may move
   others out of it, provided every one of them still has a bed.
3. People who asked for each other share a room where there is space.
4. Empty rooms are used as the `cabin_fill` setting says.

The plan is settled: whoever has a bed keeps it unless rule 1 or 2, or a change to their own
booking or room, says otherwise. A booking (a member, or a member and guest) is never split, so it
takes one or two beds in the same room. People who must share a room are handled as one *unit*.
"""

from __future__ import annotations

from itertools import combinations

from .records import Bed, CabinPlan, Room

SPREAD = "spread"

Unit = tuple[int, ...]


class Seating:
    """One trip's plan being sorted.

    `seats` maps each member going to the beds their booking takes, in the order they got their
    place. `mutual` maps a member to the others going who asked for them and were asked back.
    """

    def __init__(self, plan: CabinPlan, seats: dict[int, int], mutual: dict[int, set[int]], fill: str):
        self.plan = plan
        self.seats = seats
        self.mutual = mutual
        self.fill = fill
        self.rooms = {room.name: room for room in plan.rooms}
        self._order = {member_id: position for position, member_id in enumerate(seats)}

    # ----- units and rooms -----------------------------------------------------------------------

    def unit_of(self, member_id: int) -> Unit:
        group = next((group for group in self.plan.groups if member_id in group), [member_id])
        return tuple(sorted((m for m in group if m in self.seats), key=self._order.get))

    def units(self) -> list[Unit]:
        return list(dict.fromkeys(self.unit_of(member_id) for member_id in self.seats))

    def size(self, unit: Unit) -> int:
        return sum(self.seats[member_id] for member_id in unit)

    def room_of(self, unit: Unit) -> str | None:
        """The room the whole unit is in, or None if they have no bed."""
        bed = self.plan.beds.get(unit[0])
        return bed.room if bed else None

    def free(self, room: str, ignoring: Unit = ()) -> int:
        taken = sum(bed.seats for member_id, bed in self.plan.beds.items()
                    if bed.room == room and member_id not in ignoring)
        return self.rooms[room].beds - taken

    def pinned(self, unit: Unit) -> bool:
        return any(member_id in self.plan.placed for member_id in unit)

    def needs_access(self, unit: Unit) -> bool:
        return any(member_id in self.plan.needs_access for member_id in unit)

    def put(self, unit: Unit, room: str) -> None:
        for member_id in unit:
            self.plan.beds[member_id] = Bed(room, self.seats[member_id])

    def take_up(self, unit: Unit) -> None:
        for member_id in unit:
            self.plan.beds.pop(member_id, None)

    def _fitting(self, size: int, need_access: bool) -> list[str]:
        return [room.name for room in self.plan.rooms
                if self.free(room.name) >= size and (room.accessible or not need_access)]

    def _fill_key(self, room: str) -> tuple[int, int]:
        position = self.plan.rooms.index(self.rooms[room])
        return (-self.free(room) if self.fill == SPREAD else 0, position)

    def _friends(self, unit: Unit) -> set[int]:
        return {friend for member_id in unit for friend in self.mutual.get(member_id, ())} - set(unit)

    def _friends_in(self, unit: Unit, room: str) -> int:
        return sum(1 for friend in self._friends(unit)
                   if friend in self.plan.beds and self.plan.beds[friend].room == room)

    # ----- sorting -------------------------------------------------------------------------------

    def sort(self) -> None:
        """Bring the plan up to date. Running it again with nothing changed moves nobody."""
        self._forget_stale_entries()
        self._keep_who_still_fits()
        unseated = [unit for unit in self.units() if self.room_of(unit) is None]
        for unit in unseated:
            if self.needs_access(unit):
                self._seat(unit, unseated)
        self._move_to_accessible_rooms()
        self._seat_everyone([unit for unit in unseated if self.room_of(unit) is None])

    def _forget_stale_entries(self) -> None:
        """Beds of people no longer going, or in rooms that no longer exist."""
        plan = self.plan
        plan.beds = {member_id: bed for member_id, bed in plan.beds.items()
                     if member_id in self.seats and bed.room in self.rooms}
        plan.placed &= set(plan.beds)

    def _keep_who_still_fits(self) -> None:
        """Everyone keeps their room if their whole unit still fits there.

        Units that have changed (a guest added, someone joining a group) are fitted in after the
        unchanged ones, so a change never costs a bystander their bed.
        """
        before, pins = dict(self.plan.beds), set(self.plan.placed)
        self.plan.beds, self.plan.placed = {}, set()

        def changed(unit: Unit) -> bool:
            return (any(m not in before or before[m].seats != self.seats[m] for m in unit)
                    or len({before[m].room for m in unit}) > 1)

        for unit in sorted(self.units(), key=lambda u: (changed(u), not any(m in pins for m in u))):
            held = [before[m].room for m in unit if m in before]
            pinned_rooms = [before[m].room for m in unit if m in pins]
            for room in pinned_rooms + sorted(held, key=held.count, reverse=True):
                if self.free(room) >= self.size(unit):
                    self.put(unit, room)
                    if pinned_rooms and room == pinned_rooms[0]:
                        self.plan.placed.update(unit)
                    break

    def _seat_everyone(self, unseated: list[Unit]) -> None:
        """Give beds to those without: groups first, then friends together, then everyone else."""
        unseated = sorted(unseated, key=lambda u: (len(u) < 2, not self._friends(u)))
        done: set[Unit] = set()
        for first in unseated:
            if first in done:
                continue
            circle = self._circle(first, unseated)
            done.update(circle)
            everyone = tuple(m for unit in circle for m in unit)
            rooms = self._fitting(self.size(everyone), self.needs_access(everyone))
            if len(circle) > 1 and rooms:
                self.put(everyone, self._best(everyone, rooms))
                continue
            for unit in circle:
                self._seat(unit, circle)

    def _circle(self, first: Unit, unseated: list[Unit]) -> list[Unit]:
        """The units without a bed that are linked to this one by mutual requests."""
        circle = [first]
        for unit in circle:  # grows as it is walked
            friends = self._friends(unit)
            circle += [other for other in unseated if other not in circle and friends & set(other)]
        return circle

    def _best(self, unit: Unit, rooms: list[str]) -> str:
        return min(rooms, key=lambda room: (-self._friends_in(unit, room), self._fill_key(room)))

    def _seat(self, unit: Unit, waiting: list[Unit]) -> None:
        """One unit, beside friends if possible; else where a friend still to be seated can follow."""
        rooms = self._fitting(self.size(unit), self.needs_access(unit))
        if not rooms:
            if self.needs_access(unit):
                self._make_room(unit)
            return
        friends = [self.size(other) for other in waiting
                   if other != unit and self.room_of(other) is None and self._friends(unit) & set(other)]

        def key(room: str) -> tuple:
            lonely = bool(friends) and self.free(room) < self.size(unit) + min(friends)
            return (-self._friends_in(unit, room), lonely, self._fill_key(room))

        self.put(unit, min(rooms, key=key))

    # ----- accessible rooms ----------------------------------------------------------------------

    def _move_to_accessible_rooms(self) -> None:
        """People with a bed who need an accessible one and have not got it."""
        for unit in self.units():
            room = self.room_of(unit)
            if room is None or self.rooms[room].accessible or self.pinned(unit) or not self.needs_access(unit):
                continue
            rooms = self._fitting(self.size(unit), need_access=True)
            if rooms:
                self.put(unit, self._best(unit, rooms))
            else:
                self._make_room(unit)

    def _make_room(self, unit: Unit) -> None:
        """Move others out of an accessible room for `unit`, only if each of them gets another bed.

        Of the ways to do it, takes the one that separates fewest friends and moves fewest people.
        Does nothing if there is no way; `unit` then stays as it was.
        """
        best: tuple | None = None
        size = self.size(unit)
        for index, room in enumerate(self.plan.rooms):
            if not room.accessible or room.beds < size:
                continue
            short = size - self.free(room.name, ignoring=unit)
            elsewhere = {other.name: self.free(other.name, ignoring=unit)
                         for other in self.plan.rooms if other.name != room.name}
            if short > sum(elsewhere.values()):
                continue
            movable = [other for other in self.units()
                       if other != unit and self.room_of(other) == room.name
                       and not self.pinned(other) and not self.needs_access(other)]
            for count in range(1, short + 1):
                for leaving in combinations(movable, count):
                    moved = sum(self.size(other) for other in leaving)
                    if moved < short:
                        continue
                    cost = (self._friendships_broken(leaving, room), moved, index)
                    if best and cost >= best[0]:
                        continue
                    homes = self._rehouse(sorted(leaving, key=self.size, reverse=True), elsewhere)
                    if homes is not None:
                        best = (cost, room.name, homes)
        if best:
            _, room_name, homes = best
            self.take_up(unit)
            for other, home in homes:
                self.put(other, home)
            self.put(unit, room_name)

    def _friendships_broken(self, leaving: tuple[Unit, ...], room: Room) -> int:
        gone = {member_id for unit in leaving for member_id in unit}
        return sum(1 for member_id in gone for friend in self.mutual.get(member_id, ())
                   if friend not in gone and friend in self.plan.beds
                   and self.plan.beds[friend].room == room.name)

    def _rehouse(self, units: list[Unit], free: dict[str, int]) -> list[tuple[Unit, str]] | None:
        if not units:
            return []
        unit, rest = units[0], units[1:]
        for room in sorted((r for r in free if free[r] >= self.size(unit)), key=self._fill_key):
            homes = self._rehouse(rest, {**free, room: free[room] - self.size(unit)})
            if homes is not None:
                return [(unit, room)] + homes
        return None

    # ----- a new request between people who already have beds ------------------------------------

    def bring_together(self, member_id: int) -> None:
        """Join this member to friends in other rooms, moving nobody else."""
        for friend in sorted(self.mutual.get(member_id, ()), key=self._order.get):
            mine, theirs = self.unit_of(member_id), self.unit_of(friend)
            here, there = self.room_of(mine), self.room_of(theirs)
            if here is None or there is None or here == there:
                continue
            if not (self._join(mine, there) or self._join(theirs, here)):
                self._move_both(mine, theirs)

    def _may_move(self, unit: Unit, room: str) -> bool:
        """Free to go there: not placed by an organiser, and no stairs problem."""
        return not self.pinned(unit) and (self.rooms[room].accessible or not self.needs_access(unit))

    def _join(self, unit: Unit, room: str) -> bool:
        """Move to a friend's room, if that leaves this unit with more friends, not fewer."""
        if not self._may_move(unit, room) or self.free(room) < self.size(unit):
            return False
        if self._friends_in(unit, room) <= self._friends_in(unit, self.room_of(unit)):
            return False
        self.put(unit, room)
        return True

    def _move_both(self, mine: Unit, theirs: Unit) -> None:
        """Neither room has space: a third one takes both, unless one already has a friend beside them."""
        both = mine + theirs
        if self._friends_in(mine, self.room_of(mine)) or self._friends_in(theirs, self.room_of(theirs)):
            return
        rooms = [room for room in self._fitting(self.size(both), need_access=False)
                 if self._may_move(mine, room) and self._may_move(theirs, room)]
        if rooms:
            self.put(both, self._best(both, rooms))

"""The sorting itself: who goes in which room. Pure: it reads what it is given and returns a plan.

In order of importance:

1. The organiser's pins. They beat every rule and request.
2. Groups the organiser said must stay together: all in one room, or none of them gets a bed.
3. A member who cannot manage stairs only ever gets an accessible room. A member and their guest
   are always in the same room.
4. Members who named each other share. A one-sided request counts for nothing.
5. Everyone else, in sign-up order, filled as `cabin_fill` says.

Given a `previous` plan (one members have been told), everyone in it stays put unless a rule above
forces a move. Other people are only moved to make way for a group or for someone who cannot manage
stairs, and only if each of them still has a bed afterwards.
"""

from __future__ import annotations

from itertools import combinations

from .cabins import Bed, Cabins, Room

IN_ORDER = "in_order"   # fill the first room until it is full
SPREAD = "spread"       # use the room with most free beds
FILLS = (IN_ORDER, SPREAD)


def arrange(cabins: Cabins, going: dict[int, int], mutual: dict[int, set[int]], fill: str,
            previous: dict[int, Bed]) -> dict[int, Bed]:
    """`going` is beds needed by member, in sign-up order; `mutual` is who named each other."""
    sorter = _Sorter(cabins, going, mutual, fill)
    if cabins.rooms:
        sorter.place_pins()
        sorter.keep(previous)
        sorter.place_groups(previous)
        sorter.place_step_free()
        sorter.place_everyone_else()
    return {member_id: Bed(sorter.placed[member_id], going[member_id])
            for member_id in going if member_id in sorter.placed}


def merged_groups(groups: list[list[int]]) -> list[list[int]]:
    """Groups sharing a member are one group."""
    merged: list[set[int]] = []
    for group in groups:
        joined = set(group)
        for other in [other for other in merged if other & joined]:
            joined |= other
            merged.remove(other)
        merged.append(joined)
    return [sorted(group) for group in merged]


class _Sorter:
    def __init__(self, cabins: Cabins, going: dict[int, int], mutual: dict[int, set[int]], fill: str):
        self.rooms = cabins.rooms
        self.pins = {m: room for m, room in cabins.pins.items() if m in going and cabins.room(room)}
        self.step_free = set(cabins.step_free) & set(going)
        groups = ([m for m in going if m in group] for group in merged_groups(cabins.together))
        self.groups = [group for group in groups if len(group) > 1]
        self.grouped = {m for group in self.groups for m in group}
        self.going = going
        self.mutual = mutual
        self.fill = fill
        self.placed: dict[int, str] = {}

    # ----- counting beds ------------------------------------------------------------------------

    def _beds(self, members) -> int:
        return sum(self.going[m] for m in members)

    def _occupants(self, room: Room) -> list[int]:
        return [m for m, name in self.placed.items() if name == room.name]

    def _free(self, room: Room) -> int:
        return room.beds - self._beds(self._occupants(room))

    def _allowed(self, members) -> list[Room]:
        """The rooms these people may sleep in."""
        if self.step_free & set(members):
            return [room for room in self.rooms if room.accessible]
        return list(self.rooms)

    def _partners_in(self, room: Room, members) -> int:
        return sum(len(self.mutual.get(m, set()) & set(self._occupants(room))) for m in members)

    def _choose(self, members, rooms: list[Room]) -> Room | None:
        """A room with a free bed for each: beside bunkmates first, then by the club's fill rule."""
        fitting = [room for room in rooms if self._free(room) >= self._beds(members)]
        if not fitting:
            return None
        return max(fitting, key=lambda room: (self._partners_in(room, members),
                                              self._free(room) if self.fill == SPREAD else 0,
                                              -self.rooms.index(room)))

    def _put(self, members, room: Room) -> None:
        for member_id in members:
            self.placed[member_id] = room.name

    # ----- the steps ----------------------------------------------------------------------------

    def place_pins(self) -> None:
        for member_id in self.going:
            if member_id in self.pins:
                room = next(room for room in self.rooms if room.name == self.pins[member_id])
                if self._free(room) >= self.going[member_id]:
                    self.placed[member_id] = room.name

    def keep(self, previous: dict[int, Bed]) -> None:
        """Those already told stay put. Whoever now needs more beds than before is seated last."""
        def order(member_id: int):
            return (self.going[member_id] > previous[member_id].beds, member_id not in self.step_free)

        for member_id in sorted((m for m in self.going if m in previous and m not in self.pins), key=order):
            for room in self._allowed([member_id]):
                if room.name == previous[member_id].room and self._free(room) >= self.going[member_id]:
                    self.placed[member_id] = room.name

    def place_groups(self, previous: dict[int, Bed]) -> None:
        apart = [group for group in self.groups
                 if len(rooms := {self.placed.get(m) for m in group}) > 1 or None in rooms]
        # All of them get up first, so no group is refused a bed another is about to leave.
        for member_id in (m for group in apart for m in group if m not in self.pins):
            self.placed.pop(member_id, None)
        apart.sort(key=lambda group: (not self.step_free & set(group), not set(previous) & set(group)))
        for group in apart:
            self._gather(group, previous)

    def _gather(self, group: list[int], previous: dict[int, Bed]) -> None:
        rest = [m for m in group if m not in self.pins]
        pinned = [m for m in group if m in self.pins]
        if any(m not in self.placed for m in pinned):
            return  # the pinned one has no bed there, so neither has the rest
        rooms = self._allowed(rest)
        if pinned:
            # The group follows its pinned member; pins to two rooms leave nowhere to follow.
            rooms = [room for room in rooms if {room.name} == {self.pins[m] for m in pinned}]
        before = [previous[m].room for m in rest if m in previous]
        rooms.sort(key=lambda room: -before.count(room.name))
        old = next((r for r in rooms if r.name in before and self._free(r) >= self._beds(rest)), None)
        room = old or self._choose(rest, rooms)
        if room:
            self._put(rest, room)
        else:
            self._make_room(rest, rooms)

    def place_step_free(self) -> None:
        for member_id in self.going:
            if member_id in self.step_free and self._waiting_for_a_bed(member_id):
                rooms = self._allowed([member_id])
                room = self._choose([member_id], rooms)
                if room:
                    self._put([member_id], room)
                else:
                    self._make_room([member_id], rooms)

    def place_everyone_else(self) -> None:
        clusters = self._clusters([m for m in self.going
                                   if m not in self.step_free and self._waiting_for_a_bed(m)])

        def order(cluster: list[int]):
            beside_someone = any(self.mutual.get(m, set()) & set(self.placed) for m in cluster)
            return (not beside_someone, -self._beds(cluster) if len(cluster) > 1 else 0)

        for cluster in sorted(clusters, key=order):
            self._place_cluster(cluster)

    def _waiting_for_a_bed(self, member_id: int) -> bool:
        """Grouped and pinned members are settled by their own steps, never one at a time."""
        return member_id not in self.placed and member_id not in self.pins and member_id not in self.grouped

    # ----- bunkmates ------------------------------------------------------------------------------

    def _clusters(self, members: list[int]) -> list[list[int]]:
        """Split into those linked by mutual requests, keeping sign-up order."""
        remaining = list(members)
        clusters = []
        while remaining:
            cluster = self._linked(remaining[0], remaining, limit=None)
            clusters.append(cluster)
            remaining = [m for m in remaining if m not in cluster]
        return clusters

    def _linked(self, first: int, members: list[int], limit: int | None) -> list[int]:
        found = [first]
        for member_id in found:  # grows as it goes
            for other in members:
                if (other in self.mutual.get(member_id, set()) and other not in found
                        and (limit is None or self._beds(found) + self.going[other] <= limit)):
                    found.append(other)
        return found

    def _place_cluster(self, cluster: list[int]) -> None:
        """All in one room if possible; otherwise in the largest linked parts that fit."""
        remaining = list(cluster)
        while remaining:
            room = self._choose(remaining, self._allowed(remaining))
            if room:
                self._put(remaining, room)
                return
            parts = []
            for first in remaining:
                most = max((self._free(r) for r in self._allowed([first])), default=0)
                if self.going[first] <= most:
                    parts.append(self._linked(first, remaining, most))
            if not parts:
                return  # no bed for any of them
            part = max(parts, key=len)
            self._put(part, self._choose(part, self._allowed(part)))
            remaining = [m for m in remaining if m not in part]

    # ----- moving others out of the way ---------------------------------------------------------

    def _make_room(self, members: list[int], rooms: list[Room]) -> None:
        """Move as few people as possible out of one of `rooms`, all of them into other beds."""
        needed = self._beds(members)
        if sum(self._free(room) for room in self.rooms) < needed:
            return
        for room in rooms:
            shortfall = needed - self._free(room)
            movable = self._movable(room)
            if room.beds < needed or sum(self._beds(unit) for unit in movable) < shortfall:
                continue
            choices = [choice for size in range(1, min(shortfall, len(movable)) + 1)
                       for choice in combinations(movable, size)
                       if sum(self._beds(unit) for unit in choice) >= shortfall]
            def cost(choice):
                leaving = {m for unit in choice for m in unit}
                parted = sum(len(self.mutual.get(m, set()) & set(self._occupants(room)) - leaving) for m in leaving)
                return (self._beds(leaving), len(leaving), parted)

            for choice in sorted(choices, key=cost):
                if self._swap_in(members, room, list(choice)):
                    return

    def _movable(self, room: Room) -> list[tuple[int, ...]]:
        """Who could be moved: never the pinned or the step-free; a group only as a whole."""
        here = self._occupants(room)
        fixed = set(self.pins) | self.step_free
        units = [tuple(m for m in group if m in here) for group in self.groups]
        units += [(m,) for m in here if m not in self.grouped]
        return [unit for unit in units if unit and not fixed & set(unit)]

    def _swap_in(self, members: list[int], room: Room, leaving: list[tuple[int, ...]]) -> bool:
        before = dict(self.placed)
        for unit in leaving:
            for member_id in unit:
                del self.placed[member_id]
        self._put(members, room)
        elsewhere = [other for other in self.rooms if other is not room]
        for unit in sorted(leaving, key=self._beds, reverse=True):
            upstairs = [other for other in elsewhere if not other.accessible]
            new_room = self._choose(unit, upstairs) or self._choose(unit, elsewhere)
            if new_room is None:
                self.placed = before
                return False
            self._put(unit, new_room)
        return True

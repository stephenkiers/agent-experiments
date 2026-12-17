"""Who sleeps where: the sorting itself, with no knowledge of trips, mail or storage.

In the order they matter:

1. A bed placed by an organiser's hand stays put and beats everything below.
2. Rooms are never overfilled, and a booking with a guest takes two beds in one room.
3. People who must stay together share one room or none of them gets a bed.
4. Someone who cannot manage stairs gets an accessible room. Others are moved out of the way for
   this if each of them can have another bed; nobody loses a bed over it.
5. People who named each other share a room where it can be done.

People who already have a bed are otherwise left where they are.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

IN_ORDER = "in_order"   # fill the first room, then the next
SPREAD = "spread"       # use the room with the most free beds
FILL_RULES = (IN_ORDER, SPREAD)

MOST_MOVED_FOR_ACCESS = 6   # bookings moved out of one room; keeps the search short


@dataclass(frozen=True)
class Room:
    name: str
    beds: int
    accessible: bool = False


class Seating:
    """One trip's beds. `plan` maps a member to (room name, beds taken) and is changed in place."""

    def __init__(self, rooms: list[Room], seats: dict[int, int], plan: dict[int, tuple[str, int]],
                 together: list[list[int]], pairs: set[frozenset[int]], needs_access: set[int],
                 by_hand: dict[int, str], fill: str = IN_ORDER):
        self.rooms = {room.name: room for room in rooms}
        self.seats = seats          # everyone going, in the order they got their place
        self.plan = plan
        self.pairs = {pair for pair in pairs if all(member in seats for member in pair)}
        self.needs_access = needs_access
        self.by_hand = by_hand
        self.fill = fill
        self.order = {member: index for index, member in enumerate(seats)}
        self.unit_of = {member: (member,) for member in seats}
        for group in together:
            unit = tuple(sorted((m for m in group if m in seats), key=self.order.__getitem__))
            for member in unit:
                self.unit_of[member] = unit

    # ----- looking -----------------------------------------------------------------------------

    def free_beds(self, room: str) -> int:
        return self.rooms[room].beds - sum(seats for name, seats in self.plan.values() if name == room)

    def occupants(self, room: str) -> list[int]:
        return [member for member in self.seats if member in self.plan and self.plan[member][0] == room]

    def _needs(self, unit) -> bool:
        return any(member in self.needs_access for member in unit)

    def _hand_rooms(self, unit) -> set[str]:
        return {self.by_hand[m] for m in self.unit_of[unit[0]] if m in self.by_hand}

    def _allowed_rooms(self, unit) -> list[Room]:
        """Rooms these (unseated) members of one unit may go in, leaving free beds aside."""
        by_hand = self._hand_rooms(unit)
        beside = {self.plan[m][0] for m in self.unit_of[unit[0]] if m in self.plan}
        only = by_hand or beside
        rooms = [room for room in self.rooms.values() if not only or room.name in only]
        if self._needs(unit) and not by_hand:
            rooms = [room for room in rooms if room.accessible]
        return rooms

    def _partners_in(self, unit, room: str) -> int:
        return sum(1 for pair in self.pairs for member in unit
                   if member in pair and any(other in pair for other in self.occupants(room) if other != member))

    def _best_room(self, unit, rooms: list[Room]) -> str | None:
        size = sum(self.seats[member] for member in unit)
        fitting = [room.name for room in rooms if self.free_beds(room.name) >= size]
        if not fitting:
            return None
        listed = list(self.rooms)

        def preference(name: str):
            emptiest_first = -self.free_beds(name) if self.fill == SPREAD else 0
            return (-self._partners_in(unit, name), emptiest_first, listed.index(name))

        return min(fitting, key=preference)

    # ----- changing ----------------------------------------------------------------------------

    def _put(self, unit, room: str) -> None:
        for member in unit:
            self.plan[member] = (room, self.seats[member])

    def _take_out(self, unit) -> None:
        for member in unit:
            self.plan.pop(member, None)

    def tidy(self) -> None:
        """Forget beds that no longer stand: people gone, rooms gone or smaller, guests added."""
        for member, (room, _) in list(self.plan.items()):
            if member not in self.seats or room not in self.rooms or self.by_hand.get(member, room) != room:
                del self.plan[member]
        grown = {member for member, (_, seats) in self.plan.items() if self.seats[member] > seats}
        for member, (room, _) in list(self.plan.items()):
            self.plan[member] = (room, self.seats[member])
        for room in self.rooms:
            while self.free_beds(room) < 0:
                # Those who now need more beds go first, then the latest to get a place.
                leaver = max(self.occupants(room),
                             key=lambda m: (m in grown, m not in self.by_hand, self.order[m]))
                # A new guest moves only their own booking; a smaller room displaces the whole group.
                self._take_out((leaver,) if leaver in grown else self.unit_of[leaver])

    def move_to_accessible_rooms(self) -> None:
        """Someone with a bed who has since said they need an accessible room moves to one."""
        for member in list(self.seats):
            if member not in self.plan or member not in self.needs_access:
                continue
            unit = self.unit_of[member]
            if self.rooms[self.plan[member][0]].accessible or self._hand_rooms(unit):
                continue
            before = dict(self.plan)
            self._take_out(unit)
            room = self._best_room(unit, self._allowed_rooms(unit))
            if room:
                self._put(unit, room)
            elif not self._make_room(unit):
                self._restore(before)  # nobody loses the bed they have

    def _restore(self, plan: dict) -> None:
        self.plan.clear()
        self.plan.update(plan)

    def _make_room(self, unit) -> bool:
        """Free an accessible room for `unit` by moving others, each of whom must get a bed."""
        size = sum(self.seats[member] for member in unit)
        for room in self._allowed_rooms(unit):
            movable = list(dict.fromkeys(
                self.unit_of[m] for m in self.occupants(room.name)
                if not self._needs(self.unit_of[m]) and not self._hand_rooms(self.unit_of[m])
                and all(other in self.plan and self.plan[other][0] == room.name for other in self.unit_of[m])))
            movable.sort(key=lambda moved: -self.order[moved[0]])  # latest arrivals move first
            for count in range(1, min(len(movable), MOST_MOVED_FOR_ACCESS) + 1):
                # Fewest people first, then those with no friend in the room.
                cost = lambda c: (sum(map(len, c)), sum(self._partners_in(u, room.name) for u in c))
                for moved in sorted(combinations(movable, count), key=cost):
                    if self._try_swap(unit, size, room.name, moved):
                        return True
        return False

    def _try_swap(self, unit, size: int, room: str, moved) -> bool:
        before = dict(self.plan)
        for other in moved:
            self._take_out(other)
        if self.free_beds(room) >= size:
            self._put(unit, room)
            for other in sorted(moved, key=lambda o: -sum(self.seats[m] for m in o)):
                new_room = self._best_room(other, list(self.rooms.values()))
                if new_room is None:
                    break
                self._put(other, new_room)
            else:
                return True
        self._restore(before)
        return False

    def seat_everyone(self, big_first: bool = False) -> None:
        """Give a bed to everyone who has none, keeping those who named each other side by side.

        Normally the earliest to get a place go first. `big_first` is for sorting from scratch,
        where large parties are fitted in before small ones fill the gaps.
        """
        units = list(dict.fromkeys(
            tuple(m for m in self.unit_of[member] if m not in self.plan)
            for member in self.seats if member not in self.plan))
        clusters = self._clusters(units)

        def size(unit) -> int:
            return sum(self.seats[member] for member in unit)

        def priority(cluster):
            first = (not any(self._hand_rooms(u) for u in cluster), not any(self._needs(u) for u in cluster))
            sizes = (-max(map(size, cluster)), -sum(map(size, cluster))) if big_first else ()
            return first + sizes + (min(self.order[u[0]] for u in cluster),)

        for cluster in sorted(clusters, key=priority):
            if not self._seat_in_one_room(cluster):
                self._seat_apart(cluster)

    def _clusters(self, units: list) -> list[list]:
        """Units linked, directly or through others, by people who named each other."""
        clusters: list[list] = []
        for unit in units:
            linked = [cluster for cluster in clusters
                      if any(frozenset((a, b)) in self.pairs for other in cluster for a in other for b in unit)]
            merged = [u for cluster in linked for u in cluster] + [unit]
            clusters = [cluster for cluster in clusters if cluster not in linked] + [merged]
        return clusters

    def _seat_in_one_room(self, cluster: list) -> bool:
        everyone = tuple(member for unit in cluster for member in unit)
        rooms = list(self.rooms.values())
        for unit in cluster:
            allowed = self._allowed_rooms(unit)
            rooms = [room for room in rooms if room in allowed]
        room = self._best_room(everyone, rooms)
        if room is None:
            return False
        self._put(everyone, room)
        return True

    def _seat_apart(self, cluster: list) -> None:
        waiting = sorted(cluster, key=lambda u: (not self._hand_rooms(u), not self._needs(u), self.order[u[0]]))
        while waiting:
            # Next, whoever has a partner already in a room, so chains of friends stay close.
            unit = next((u for u in waiting if any(self._partners_in(u, r) for r in self.rooms)), waiting[0])
            waiting.remove(unit)
            room = self._best_room(unit, self._allowed_rooms(unit))
            if room:
                self._put(unit, room)
            elif self._needs(unit) and not self._hand_rooms(unit):
                self._make_room(unit)

    # ----- sorting from scratch ------------------------------------------------------------------

    def _shortfall(self) -> tuple[int, int, int]:
        """What is wrong with the plan, worst first; smaller is better."""
        without_bed = len(self.seats) - len(self.plan)
        upstairs = sum(1 for m in self.needs_access if m in self.plan and not self.rooms[self.plan[m][0]].accessible)
        apart = sum(1 for pair in self.pairs
                    if len({self.plan.get(m, (None, m))[0] for m in pair}) > 1 or not pair <= set(self.plan))
        return without_bed, upstairs, apart

    def sort_again_if_better(self) -> None:
        """Before anyone has been told: sort from scratch, and keep that only if it is better.

        Nobody who has a bed now may be left without one.
        """
        before, shortfall, had_bed = dict(self.plan), self._shortfall(), set(self.plan)
        if not any(shortfall):
            return
        for member in list(self.plan):
            if member not in self.by_hand:
                del self.plan[member]
        self.seat_everyone(big_first=True)
        if not (had_bed <= set(self.plan) and self._shortfall() < shortfall):
            self._restore(before)

    def settle(self) -> None:
        self.tidy()
        self.move_to_accessible_rooms()
        self.seat_everyone()

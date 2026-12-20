"""The club's rules for rooms on a trip: who sleeps where, and who is told.

- The plan is made when the organiser enters the rooms, and kept up to date from then until the
  trip starts. A settled plan stays settled: sign-ups and drop-outs move nobody already placed.
- Two people who name each other share a room if they can. One-sided wishes do nothing.
- People the organiser keeps together are never split: if no room takes them all, none has a bed.
- Someone the organiser has placed stays there, whatever the rules or wishes say.
- Someone who cannot manage stairs gets an accessible room, moving others if nobody loses a bed.
- A booking with a guest takes two beds in one room.
- Each person is told their own room, and told again only when it changes.
"""

from __future__ import annotations

from . import notices as tell
from .membership import find_member_by_address, same_address
from .notices import Notice
from .places import TripPlaces
from .records import Bed, Booking, CabinPlan, ClubRecord, Member, Room, Trip
from .refusals import Refusal, not_found
from .rooming import Space, Unit, assign, make_way


# ----- what people ask for -------------------------------------------------------------------------

def set_rooms(places: TripPlaces, trip: Trip, rooms: list[Room]) -> None:
    refuse_if_over(places, trip)
    plan = trip.cabins
    plan.rooms = rooms
    names = {room.name for room in rooms}
    plan.beds = {member: bed for member, bed in plan.beds.items() if bed.room in names}
    plan.locks = {member: room for member, room in plan.locks.items() if room in names}


def record_wishes(places: TripPlaces, trip: Trip, member: Member, addresses: list[str] | None,
                  accessible: bool | None, limit: int) -> None:
    """Keep what a member asks for. Addresses nobody uses are kept too, and nothing is said."""
    refuse_if_over(places, trip)
    plan = trip.cabins
    if addresses is not None:
        wanted = [same_address(address) for address in addresses]
        wanted = list(dict.fromkeys(a for a in wanted if a and a != same_address(member.email)))
        if len(wanted) > limit:
            raise Refusal(400, f"You can name at most {limit} people to share with.", "too_many_bunkmates")
        plan.wishes[member.id] = wanted
    if accessible is True:
        plan.accessible.add(member.id)
    elif accessible is False:
        plan.accessible.discard(member.id)


def keep_together(places: TripPlaces, trip: Trip, member_ids: list[int]) -> None:
    """Two or more people join any sets they are already in; one person alone is released."""
    refuse_if_over(places, trip)
    plan = trip.cabins
    if len(member_ids) == 1:
        plan.together = [[m for m in group if m != member_ids[0]] for group in plan.together]
    else:
        joined = list(member_ids)
        apart = []
        for group in plan.together:
            if set(group) & set(member_ids):
                joined.extend(group)
            else:
                apart.append(group)
        plan.together = apart + [list(dict.fromkeys(joined))]
    plan.together = [group for group in plan.together if len(group) > 1]


def place(places: TripPlaces, trip: Trip, member: Member, room_name: str | None) -> None:
    """The organiser puts someone in a room to stay; `None` lifts that, leaving them where they are."""
    _refuse_if_cancelled(trip)
    plan = trip.cabins
    if room_name is None:
        plan.locks.pop(member.id, None)
        return
    room = plan.room(room_name)
    if room is None:
        raise not_found("room")
    booking = next((b for b in trip.going if b.member_id == member.id), None)
    if booking is None:
        raise Refusal(409, "That member does not have a place on this trip.", "not_going")
    taken = sum(bed.seats for other, bed in plan.beds.items() if bed.room == room.name and other != member.id)
    if taken + booking.seats > room.beds:
        raise Refusal(409, f"{room.name} is full.", "room_full")
    plan.beds[member.id] = Bed(room.name, booking.seats)
    plan.locks[member.id] = room.name
    announce(places, trip)  # settling stops once a trip starts, but the organiser may still step in


def refuse_if_over(places: TripPlaces, trip: Trip) -> None:
    _refuse_if_cancelled(trip)
    if trip.has_started(places.now):
        raise Refusal(409, "This trip has already started, so its rooms can no longer change.", "trip_started")


def _refuse_if_cancelled(trip: Trip) -> None:
    if trip.cancelled:
        raise Refusal(409, "This trip has been cancelled.", "trip_cancelled")


# ----- settling the plan ---------------------------------------------------------------------------

def settle(places: TripPlaces, trip: Trip) -> None:
    """Bring the plan up to date with who is going. Safe to call at any time; repeats do nothing."""
    plan = trip.cabins
    if not plan.rooms and not plan.beds and not plan.told:
        return
    _Settling(places.record, trip).run()
    announce(places, trip)


class _Settling:
    def __init__(self, record: ClubRecord, trip: Trip):
        self.plan = trip.cabins
        self.bookings: dict[int, Booking] = {b.member_id: b for b in trip.going}
        self.order = {member: len(trip.going) - i for i, member in enumerate(self.bookings)}
        self.friends = mutual_wishes(record, self.plan, self.bookings)
        self.parties = _parties(self.plan, list(self.bookings))

    def run(self) -> None:
        plan = self.plan
        plan.beds = {m: bed for m, bed in plan.beds.items() if m in self.bookings}
        plan.locks = {m: room for m, room in plan.locks.items() if m in self.bookings}
        self._empty_overfull_rooms()
        self._return_placed_people()
        for party in self.parties:
            self._lift_those_who_need_another_room(party)
        self._house_stairs_free()
        self._fill([unit for unit in self._waiting_units() if not unit.stairs_free])
        for member, bed in plan.beds.items():
            bed.seats = self.bookings[member].seats

    # ----- making what is there fit -------------------------------------------------------------

    def _empty_overfull_rooms(self) -> None:
        """Beds were cut, or a guest joined. Whoever grew goes first, then those not placed by hand,
        latest sign-up first. A lock on a room that has lost beds is dropped."""
        plan = self.plan
        for room in plan.rooms:
            while True:
                here = [m for m, bed in plan.beds.items() if bed.room == room.name]
                if sum(self.bookings[m].seats for m in here) <= room.beds:
                    break
                leaver = min(here, key=lambda m: (self.bookings[m].seats <= plan.beds[m].seats,
                                                  m in plan.locks, self.order[m]))
                if self.bookings[leaver].seats <= plan.beds[leaver].seats:
                    plan.locks.pop(leaver, None)
                del plan.beds[leaver]

    def _return_placed_people(self) -> None:
        for member, room in self.plan.locks.items():
            seats = self.bookings[member].seats
            bed = self.plan.beds.get(member)
            if (bed is None or bed.room != room) and self._space(room).free >= seats:
                self.plan.beds[member] = Bed(room, seats)

    def _lift_those_who_need_another_room(self, party: list[int]) -> None:
        """Take out of bed anyone upstairs who cannot be, and any party that has come apart."""
        beds = self.plan.beds
        loose = [m for m in party if m not in self.plan.locks]
        if self._stairs_free(party):
            for member in loose:
                if member in beds and not self.plan.room(beds[member].room).accessible:
                    del beds[member]
        locked_rooms = self._locked_rooms(party)
        if locked_rooms:
            for member in loose:
                if member in beds and beds[member].room not in locked_rooms:
                    del beds[member]
            return
        housed = [m for m in loose if m in beds]
        if not housed or (len(housed) == len(party) and len({beds[m].room for m in party}) == 1):
            return
        rooms = {beds[m].room for m in housed}
        others = [m for m in party if m not in beds]
        needed = sum(self.bookings[m].seats for m in others)
        if len(rooms) == 1 and self._space(next(iter(rooms))).free >= needed:
            self._put(others, next(iter(rooms)))
            return
        for member in housed:
            del beds[member]

    # ----- filling free beds --------------------------------------------------------------------

    def _house_stairs_free(self) -> None:
        self._fill([unit for unit in self._waiting_units() if unit.stairs_free])
        for unit in [u for u in self._waiting_units() if u.stairs_free]:
            found = make_way(unit, self._spaces(), self._movable(), self.friends)
            if found is None:
                continue
            room, moves = found
            for moved, target in moves:
                self._put(moved.members, target)
            self._put(unit.members, room)

    def _fill(self, units: list[Unit]) -> None:
        for unit, room in zip(units, assign(self._spaces(), units, self.friends)):
            if room is not None:
                self._put(unit.members, room)

    def _put(self, members, room: str) -> None:
        for member in members:
            self.plan.beds[member] = Bed(room, self.bookings[member].seats)

    # ----- the plan as the sorting sees it ------------------------------------------------------

    def _waiting_units(self) -> list[Unit]:
        units = []
        for party in self.parties:
            members = [m for m in party if m not in self.plan.beds and m not in self.plan.locks]
            if members:
                units.append(self._unit(party, members, self._locked_rooms(party) or None))
        return units

    def _unit(self, party: list[int], members: list[int], only_rooms) -> Unit:
        return Unit(tuple(members), sum(self.bookings[m].seats for m in members), self._stairs_free(party),
                    only_rooms, sum(self.order[m] for m in members))

    def _movable(self) -> dict[str, list[Unit]]:
        """Parties that may be moved to make way: nobody placed by hand, nobody needing the room."""
        movable: dict[str, list[Unit]] = {}
        for party in self.parties:
            if self._stairs_free(party) or self._locked_rooms(party):
                continue
            if all(m in self.plan.beds for m in party):
                room = self.plan.beds[party[0]].room
                movable.setdefault(room, []).append(self._unit(party, party, None))
        return movable

    def _spaces(self) -> list[Space]:
        return [self._space(room.name) for room in self.plan.rooms]

    def _space(self, name: str) -> Space:
        room = self.plan.room(name)
        here = {m for m, bed in self.plan.beds.items() if bed.room == name}
        return Space(name, room.beds - sum(self.bookings[m].seats for m in here), room.accessible, here)

    def _stairs_free(self, party: list[int]) -> bool:
        return any(m in self.plan.accessible for m in party)

    def _locked_rooms(self, party: list[int]) -> frozenset[str]:
        return frozenset(self.plan.locks[m] for m in party if m in self.plan.locks)


def _parties(plan: CabinPlan, going: list[int]) -> list[list[int]]:
    """Everyone going, those kept together in one list."""
    parties, taken = [], set()
    for member in going:
        if member in taken:
            continue
        group = next((g for g in plan.together if member in g), [member])
        party = [m for m in going if m in group]
        taken.update(party)
        parties.append(party)
    return parties


def mutual_wishes(record: ClubRecord, plan: CabinPlan, going) -> dict[int, set[int]]:
    named: dict[int, set[int]] = {}
    for member_id, addresses in plan.wishes.items():
        found = [find_member_by_address(record, address) for address in addresses]
        named[member_id] = {m.id for m in found if m}
    return {member: {other for other in others if other in going and member in named.get(other, ())}
            for member, others in named.items() if member in going}


# ----- telling people -------------------------------------------------------------------------------

def announce(places: TripPlaces, trip: Trip) -> None:
    """Mail each person whose own room is not the one they were last told."""
    plan = trip.cabins
    going = [booking.member_id for booking in trip.going]
    plan.told = {m: room for m, room in plan.told.items() if m in going}
    for member_id in going:
        bed = plan.beds.get(member_id)
        room = bed.room if bed else None
        if member_id not in plan.told:
            if room is None:
                continue
            kind = tell.ROOMED
        elif plan.told[member_id] == room:
            continue
        else:
            kind = tell.ROOM_CHANGED if room else tell.ROOM_LOST
        details = {"room": room or plan.told[member_id]}
        if room:
            names = mates(places.record, trip, member_id)
            details["mates"] = ("Sharing the room with you: " + ", ".join(names) if names
                                else "Nobody else is in the room with you so far.")
        plan.told[member_id] = room
        places.notices.append(Notice(kind, member_id, trip.id, details))


def mates(record: ClubRecord, trip: Trip, member_id: int) -> list[str]:
    """Who else is in the member's room, guests included, by short name only."""
    mine = trip.cabins.beds.get(member_id)
    if mine is None:
        return []
    names = []
    for booking in trip.going:
        bed = trip.cabins.beds.get(booking.member_id)
        member = record.member(booking.member_id)
        if booking.member_id == member_id or bed is None or bed.room != mine.room or member is None:
            continue
        names.append(member.short_name)
        if booking.guest_name:
            names.append(Member(0, "", booking.guest_name, "", False).short_name)
    return names


# ----- looking at the plan --------------------------------------------------------------------------

def member_view(record: ClubRecord, trip: Trip, member_id: int) -> dict:
    bed = trip.cabins.beds.get(member_id) if trip.is_going(member_id) else None
    return {"room": bed.room if bed else None,
            "mates": [{"name": name} for name in mates(record, trip, member_id)] if bed else []}


def organiser_view(record: ClubRecord, trip: Trip) -> dict:
    plan = trip.cabins

    def person(member_id: int) -> dict:
        member = record.member(member_id)
        return {"member_id": member_id, "name": member.name if member else "Former member"}

    def occupant(booking: Booking) -> dict:
        line = person(booking.member_id)
        if booking.guest_name:
            line["guest_name"] = booking.guest_name
        if booking.member_id in plan.locks:
            line["placed_by_organiser"] = True
        return line

    def in_room(name: str | None) -> list[dict]:
        return [occupant(b) for b in trip.going
                if (plan.beds[b.member_id].room if b.member_id in plan.beds else None) == name]

    asked = sorted(set(plan.wishes) | plan.accessible)
    return {
        "rooms": [{"name": r.name, "beds": r.beds, "accessible": r.accessible, "occupants": in_room(r.name)}
                  for r in plan.rooms],
        "unplaced": in_room(None),
        "together": [[person(m) for m in group] for group in plan.together],
        "requests": [{**person(m), "with": list(plan.wishes.get(m, [])), "accessible": m in plan.accessible}
                     for m in asked],
    }

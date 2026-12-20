"""The club's rules for rooms on weekend trips. A trip uses rooms once an organiser lists some.

- Until members are told, the plan is a draft, sorted afresh whenever something changes.
- Members are told `cabin_announce_days` before the trip, or sooner if an organiser says so.
  From then on people stay put; only the organiser's marks, a step-free need or the loss of a
  bed moves anyone. Whoever's own room changes is mailed.
- A hand placement beats every rule and wish, and holds until lifted or the member drops out.
- Automatic changes stop when the trip starts; organisers can still change the plan by hand.
"""

from __future__ import annotations

import json
from collections import Counter

from . import notices as tell
from .membership import same_address
from .notices import Notice
from .places import TripPlaces
from .records import Booking, ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .sorting import Room, Sorter, Unit
from .schedule import days_before


class TripCabins:
    """One trip's rooms at one moment in time."""

    def __init__(self, trip: Trip, places: TripPlaces):
        self.trip = trip
        self.plan = trip.cabins
        self.places = places
        self.record: ClubRecord = places.record
        self.settings = places.settings

    # ----- what organisers do -------------------------------------------------------------------

    def set_rooms(self, rooms: list[Room]) -> None:
        self._refuse_if_cancelled()
        self.plan.rooms = rooms
        # A hand placement survives only while its room still has a bed for it.
        free = {room.name: room.beds for room in rooms}
        for booking in self.trip.going:
            room = self.plan.pins.get(booking.member_id)
            if room is None:
                continue
            if free.get(room, 0) >= booking.seats:
                free[room] -= booking.seats
            else:
                del self.plan.pins[booking.member_id]

    def keep_together(self, member_ids: list[int]) -> None:
        self._refuse_if_cancelled()
        if len(member_ids) < 2:
            raise bad_request("Please give at least two members to keep together.", "member_ids_too_few")
        self._refuse_unknown_members(member_ids)
        group = set(member_ids)
        others = []
        for existing in self.plan.together:
            if group & set(existing):
                group |= set(existing)
            else:
                others.append(existing)
        self._refuse_if_placements_prevent(group)
        self.plan.together = others + [sorted(group)]

    def keep_apart(self, member_ids: list[int]) -> None:
        """Take these members out of whatever together group they are in."""
        self._refuse_if_cancelled()
        self._refuse_unknown_members(member_ids)
        remaining = [[m for m in group if m not in member_ids] for group in self.plan.together]
        self.plan.together = [group for group in remaining if len(group) > 1]

    def place(self, member_id: int, room_name: str | None) -> None:
        """Put a member (and their together group) in a room by hand; no room lifts that."""
        self._refuse_if_cancelled()
        if not self.trip.is_going(member_id):
            raise Refusal(409, "Only someone with a place on the trip can be given a room.", "not_going")
        group = self._group_of(member_id)
        unit = [booking for booking in self.trip.going if booking.member_id in group]
        if room_name is None:
            for booking in unit:
                self.plan.pins.pop(booking.member_id, None)
            return
        room = next((room for room in self.plan.rooms if room.name == room_name), None)
        if room is None:
            raise not_found("room")
        taken = sum(seats for member, (name, seats) in self.plan.beds.items()
                    if name == room.name and member not in group)
        if sum(booking.seats for booking in unit) > room.beds - taken:
            raise Refusal(409, "There are not enough free beds in that room.", "room_full")
        for booking in unit:
            self.plan.pins[booking.member_id] = room.name
            self.plan.beds[booking.member_id] = [room.name, booking.seats]

    def announce(self) -> None:
        """Tell members their rooms now rather than at the usual time."""
        self._refuse_if_cancelled()
        if not self.plan.rooms:
            raise Refusal(409, "This trip has no rooms yet.", "no_rooms")
        self.plan.announce_now = True

    def _refuse_if_placements_prevent(self, group: set[int]) -> None:
        pinned_to = {self.plan.pins[m] for m in group if m in self.plan.pins and self.trip.is_going(m)}
        if not pinned_to:
            return
        if len(pinned_to) > 1:
            raise Refusal(409, "You have placed these people in different rooms; lift that first.",
                          "placed_apart")
        name = pinned_to.pop()
        beds = next(room.beds for room in self.plan.rooms if room.name == name)
        taken = sum(seats for member, (room, seats) in self.plan.beds.items()
                    if room == name and member not in group
                    and (self.plan.announced or member in self.plan.pins))
        needed = sum(booking.seats for booking in self.trip.going if booking.member_id in group)
        if needed > beds - taken:
            raise Refusal(409, f"{name}, where you placed one of them, has no beds for them all.",
                          "room_full")

    def _refuse_unknown_members(self, member_ids: list[int]) -> None:
        for member_id in member_ids:
            member = self.record.member(member_id)
            if member is None or not member.active:
                raise not_found("member")

    # ----- what members do ------------------------------------------------------------------------

    def set_wishes(self, member: Member, emails: list[str] | None, step_free: bool | None) -> None:
        """Replace whichever of the two was sent. Unknown addresses are kept and do nothing."""
        self._refuse_if_cancelled()
        if self.trip.has_started(self.places.now):
            raise Refusal(409, "This trip has already started, so rooms are settled.", "trip_started")
        if emails is not None:
            wanted = list(dict.fromkeys(same_address(email) for email in emails if email.strip()))
            wanted = [email for email in wanted if email != same_address(member.email)]
            if len(wanted) > self.settings.max_bunkmates:
                raise bad_request(f"You can name at most {self.settings.max_bunkmates} bunkmates.",
                                  "too_many_bunkmates")
            self.plan.wishes[member.id] = wanted
        if step_free is True:
            self.plan.step_free = sorted(set(self.plan.step_free) | {member.id})
        elif step_free is False:
            self.plan.step_free = [m for m in self.plan.step_free if m != member.id]

    # ----- keeping the plan up to date --------------------------------------------------------------

    def bring_up_to_date(self) -> None:
        """Sort whoever needs it and tell whoever's room changed. Repeats do nothing."""
        plan = self.plan
        if not (plan.rooms or plan.beds or plan.told):
            plan.announce_now = False
            return
        going = {booking.member_id for booking in self.trip.going}
        for marks in (plan.pins, plan.beds, plan.told):
            for member_id in [m for m in marks if m not in going]:
                del marks[member_id]
        announcing = not plan.announced and bool(plan.rooms) and self._time_to_announce()
        basis = self._basis()
        if basis != plan.basis:
            plan.beds = self._arrange()
            plan.basis = basis
        if announcing:
            plan.announced = True
        plan.announce_now = False
        if plan.announced:
            self._tell_changes()

    def _time_to_announce(self) -> bool:
        if self.plan.announce_now:
            return True
        due = days_before(self.trip.starts_at, self.settings.cabin_announce_days, self.settings)
        return self.places.now >= due

    def _basis(self) -> str:
        """Everything the sorting depends on: while it is unchanged, so is the plan."""
        plan = self.plan
        return json.dumps([
            [[room.name, room.beds, room.accessible] for room in plan.rooms],
            [[booking.member_id, booking.seats] for booking in self.trip.going],
            sorted(sorted(pair) for pair in self._mutual_pairs()),
            plan.together, plan.step_free, sorted(plan.pins.items()), self.settings.cabin_fill,
        ])

    def _arrange(self) -> dict[int, list]:
        plan = self.plan
        if not plan.rooms:
            return {}
        units = self._units()
        number_of = {room.name: number for number, room in enumerate(plan.rooms)}
        sorter = Sorter(plan.rooms, units, self._mutual_pairs(), self.settings.cabin_fill)
        pinned, held, leaning, grown = {}, {}, {}, set()
        for number, unit in enumerate(units):
            pins = [plan.pins[m] for m in unit.members if m in plan.pins]
            if pins:
                pinned[number] = number_of[pins[0]]
            now_in = [plan.beds[m] for m in unit.members if m in plan.beds and plan.beds[m][0] in number_of]
            if not now_in:
                continue
            common = Counter(name for name, _ in now_in).most_common(1)[0][0]
            if len(now_in) == len(unit.members) and all(name == common for name, _ in now_in):
                held[number] = number_of[common]
                if unit.size > sum(seats for _, seats in now_in):
                    grown.add(number)
            else:
                leaning[number] = number_of[common]
        if plan.announced:
            arrangement = sorter.keep_and_fill(held, grown, pinned, leaning)
        else:
            arrangement = sorter.sort_afresh(pinned)
        seats = {booking.member_id: booking.seats for booking in self.trip.going}
        beds = {member: [plan.rooms[room].name, seats[member]]
                for unit, room in arrangement.items() for member in units[unit].members}
        # A hand placement stands even when the rest of a group cannot follow.
        for number, room in pinned.items():
            if number not in arrangement:
                name = plan.rooms[room].name
                free = plan.rooms[room].beds - sum(s for r, s in beds.values() if r == name)
                for member in units[number].members:
                    if plan.pins.get(member) == name and seats[member] <= free:
                        beds[member] = [name, seats[member]]
                        free -= seats[member]
        return beds

    def _units(self) -> list[Unit]:
        """Who must share, in the sign-up order of each unit's last member."""
        together = {member: tuple(group) for group in self.plan.together for member in group}
        units: dict[tuple, list[tuple[int, Booking]]] = {}
        for position, booking in enumerate(self.trip.going):
            key = together.get(booking.member_id, (booking.member_id,))
            units.setdefault(key, []).append((position, booking))
        ordered = sorted(units.values(), key=lambda entries: entries[-1][0])
        return [Unit(tuple(b.member_id for _, b in entries), sum(b.seats for _, b in entries),
                     any(b.member_id in self.plan.step_free for _, b in entries))
                for entries in ordered]

    def _mutual_pairs(self) -> set[frozenset]:
        by_address = {same_address(m.email): m.id for m in self.record.members.values() if m.active}
        named = {member_id: {by_address[email] for email in emails if email in by_address}
                 for member_id, emails in self.plan.wishes.items()}
        return {frozenset((member, other)) for member, others in named.items() for other in others
                if member in named.get(other, ()) and self.trip.is_going(member) and self.trip.is_going(other)}

    def _group_of(self, member_id: int) -> set[int]:
        return next((set(group) for group in self.plan.together if member_id in group), {member_id})

    def _tell_changes(self) -> None:
        for booking in self.trip.going:
            member_id = booking.member_id
            room = self.plan.beds.get(member_id, [None])[0]
            before = self.plan.told.get(member_id)
            if room == before:
                continue
            if room is None:
                kind, details = tell.ROOM_LOST, {"old_room": before}
            else:
                kind = tell.ROOM_CHANGED if member_id in self.plan.told else tell.ROOM_GIVEN
                mates = ", ".join(self._mates(member_id, room))
                details = {"room": room, "mates": mates or "nobody else so far"}
            self.plan.told[member_id] = room
            self.places.notices.append(Notice(kind, member_id, self.trip.id, details))

    # ----- looking at the plan ------------------------------------------------------------------------

    def member_view(self, viewer: Member) -> dict:
        """Their own room and who is in it, as 'Mary O.', and nothing else."""
        bed = self.plan.beds.get(viewer.id)
        told = self.plan.announced and not self.trip.cancelled
        if not (told and bed and self.trip.is_going(viewer.id)):
            return {"room": None, "mates": []}
        return {"room": bed[0], "mates": [{"name": name} for name in self._mates(viewer.id, bed[0])]}

    def _mates(self, member_id: int, room: str) -> list[str]:
        names = []
        for booking in self.trip.going:
            if booking.member_id == member_id or self.plan.beds.get(booking.member_id, [None])[0] != room:
                continue
            names.append(self._member(booking.member_id).short_name)
            if booking.guest_name:
                names.append(Member(0, "", booking.guest_name, "", False).short_name)
        return names

    def organiser_view(self) -> dict:
        def person(booking: Booking) -> dict:
            member = self._member(booking.member_id)
            line = {"member_id": member.id, "name": member.name, "phone": member.phone,
                    "placed_by_hand": member.id in self.plan.pins,
                    "accessible": member.id in self.plan.step_free}
            if booking.guest_name:
                line["guest_name"] = booking.guest_name
            return line

        rooms = [{"name": room.name, "beds": room.beds, "accessible": room.accessible,
                  "occupants": [person(b) for b in self.trip.going
                                if self.plan.beds.get(b.member_id, [None])[0] == room.name]}
                 for room in self.plan.rooms]
        unplaced = [person(b) for b in self.trip.going if b.member_id not in self.plan.beds]
        return {
            "rooms": rooms,
            "unplaced": unplaced if self.plan.rooms else [],
            "announced": self.plan.announced,
            "together": [list(group) for group in self.plan.together],
            "wishes": [{"member_id": m, "name": self._member(m).name, "with": list(emails)}
                       for m, emails in self.plan.wishes.items() if emails],
        }

    def _member(self, member_id: int) -> Member:
        return self.record.member(member_id) or Member(member_id, "", "Former member", "", False, False)

    def _refuse_if_cancelled(self) -> None:
        if self.trip.cancelled:
            raise Refusal(409, "This trip has been cancelled.", "trip_cancelled")

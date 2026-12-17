"""The club's rules for rooms on a hut weekend.

A trip has cabins once an organiser gives it rooms. The plan is kept up to date from then on:

- Until `rooms_days` before the trip the plan is a draft: nobody is mailed, and new wishes may
  re-sort it.
- From then, everyone with a bed is mailed their room, and the plan is settled: people stay put,
  and only someone whose own room changes is mailed again. The trip's contacts are told of anyone
  left without a bed.
- Once the trip has started, or if it is cancelled, the plan is frozen.
"""

from __future__ import annotations

import json
from datetime import datetime

from . import notices as tell
from .clock import days_before, write_time
from .membership import find_member_by_address, same_address
from .notices import Notice
from .places import TripPlaces
from .records import Member, Trip
from .refusals import Refusal, bad_request, not_found
from .rooming import Room, Seating


class TripCabins:
    """One trip's rooms at one moment in time; what people must be told goes on `notices`."""

    def __init__(self, trip: Trip, places: TripPlaces):
        self.trip = trip
        self.cabins = trip.cabins
        self.record = places.record
        self.settings = places.settings
        self.now = places.now
        self.notices = places.notices

    # ----- what organisers and members do --------------------------------------------------------

    def set_rooms(self, rooms: list[Room]) -> None:
        self._refuse_if_frozen()
        self.cabins.rooms = rooms
        names = {room.name for room in rooms}
        self.cabins.by_hand = {m: room for m, room in self.cabins.by_hand.items() if room in names}
        self._rearrange()

    def set_wishes(self, member: Member, addresses: list[str] | None, accessible: bool | None) -> dict:
        """What a member asks for. The reply never says whether an address belongs to anyone."""
        self._refuse_if_frozen()
        if addresses is not None:
            own = same_address(member.email)
            addresses = [a for a in dict.fromkeys(map(same_address, addresses)) if a and a != own]
            limit = self.settings.max_bunkmates
            if len(addresses) > limit:
                raise bad_request(f"You can name at most {limit} people to share with.", "too_many_bunkmates")
        pairs_before = self._pairs()
        if addresses is not None:
            self.cabins.wishes[member.id] = addresses
        if accessible is not None:
            self.cabins.needs_access.discard(member.id)
            if accessible:
                self.cabins.needs_access.add(member.id)
        if self._pairs() - pairs_before:
            self._rearrange()
        return {"with": self.cabins.wishes.get(member.id, []), "accessible": member.id in self.cabins.needs_access}

    def keep_together(self, member_ids: list[int]) -> None:
        """Record who must share a room.

        Anyone listed leaves the group they were in before; a list of one therefore frees that
        person, and an empty list clears every group on the trip.
        """
        self._refuse_if_frozen()
        kept = [[m for m in group if m not in member_ids] for group in self.cabins.together]
        self.cabins.together = [group for group in kept if len(group) > 1] if member_ids else []
        if len(member_ids) < 2:
            return
        self.cabins.together.append(list(member_ids))
        going = [m for m in member_ids if self.trip.is_going(m)]
        rooms = {self.cabins.plan[m][0] if m in self.cabins.plan else None for m in going}
        if len(rooms) > 1:  # apart now: take their beds back and seat them as one
            for member_id in going:
                if member_id not in self.cabins.by_hand:
                    self.cabins.plan.pop(member_id, None)
        self._rearrange()

    def place(self, member: Member, room_name: str | None) -> None:
        """An organiser puts someone (and their group) in a room, or lifts that with no room."""
        self._refuse_if_frozen()
        if not self.trip.is_going(member.id):
            raise Refusal(409, "Only someone with a place on the trip can be put in a room.", "not_going")
        seating = self._seating()
        unit = seating.unit_of[member.id]
        if room_name is None:
            for member_id in unit:
                self.cabins.by_hand.pop(member_id, None)
            return
        room = seating.rooms.get(room_name)
        if room is None:
            raise not_found("room")
        taken = sum(seats for m, (name, seats) in self.cabins.plan.items() if name == room.name and m not in unit)
        if taken + sum(seating.seats[m] for m in unit) > room.beds:
            raise Refusal(409, f"{room.name} does not have enough free beds.", "room_full")
        for member_id in unit:
            self.cabins.by_hand[member_id] = room.name
            self.cabins.plan[member_id] = (room.name, seating.seats[member_id])

    # ----- keeping the plan up to date -------------------------------------------------------------

    def keep_up(self) -> None:
        """Bring the plan up to date and tell whoever is due to be told. Repeats do nothing."""
        if not self.trip.is_open(self.now) or not (self.cabins.rooms or self.cabins.told):
            return
        self._forget_those_who_left()
        announcing = not self.cabins.announced and self.cabins.rooms and self.now >= self.announce_at()
        state = self._state()
        if state == self.cabins.settled_state and not announcing:
            return
        seating = self._seating()
        seating.settle()
        if announcing:
            seating.sort_again_if_better()
            self.cabins.announced = True
        self.cabins.settled_state = self._state()
        if self.cabins.announced:
            self._tell_members()
            self._tell_contacts()

    def announce_at(self) -> datetime:
        return days_before(self.trip.starts_at, self.settings.rooms_days, self.settings.reminder_hour,
                           self.settings.zone)

    def _rearrange(self) -> None:
        """After a change to what the plan is made from: seat people, and re-sort a draft."""
        seating = self._seating()
        seating.settle()
        if not self.cabins.announced:
            seating.sort_again_if_better()

    def _seating(self) -> Seating:
        return Seating(self.cabins.rooms, {b.member_id: b.seats for b in self.trip.going}, self.cabins.plan,
                       self.cabins.together, self._pairs(), self.cabins.needs_access, self.cabins.by_hand,
                       self.settings.cabin_fill)

    def _state(self) -> str:
        """Everything the plan depends on, so that an unchanged trip is not sorted again."""
        data = self.cabins.to_dict()
        return json.dumps([data, [b.to_dict() for b in self.trip.going], self.settings.cabin_fill],
                          sort_keys=True)

    def _pairs(self) -> set[frozenset[int]]:
        """Members who named each other."""
        named: dict[int, set[int]] = {}
        for member_id, addresses in self.cabins.wishes.items():
            found = (find_member_by_address(self.record, address) for address in addresses)
            named[member_id] = {member.id for member in found if member}
        return {frozenset((a, b)) for a, others in named.items() for b in others
                if a != b and a in named.get(b, ())}

    def _forget_those_who_left(self) -> None:
        going = {booking.member_id for booking in self.trip.going}
        for kept in (self.cabins.by_hand, self.cabins.told):
            for member_id in [m for m in kept if m not in going]:
                del kept[member_id]
        self.cabins.alerted &= going

    # ----- telling people ------------------------------------------------------------------------

    def _tell_members(self) -> None:
        for booking in self.trip.going:
            member_id = booking.member_id
            room = self._room_of(member_id)
            before = self.cabins.told.get(member_id)
            if room == before:
                continue
            if room is None:
                del self.cabins.told[member_id]
                self.notices.append(Notice(tell.ROOM_LOST, member_id, self.trip.id, {"room": before}))
            else:
                self.cabins.told[member_id] = room
                mates = [mate["name"] for mate in self.mates(member_id)]
                self.notices.append(Notice(tell.ROOM, member_id, self.trip.id, {
                    "room": room, "mates": ", ".join(mates) if mates else "nobody else so far"}))

    def _tell_contacts(self) -> None:
        unplaced = self._unplaced() if self.cabins.rooms else []
        if any(member_id not in self.cabins.alerted for member_id in unplaced):
            names = "\n".join(self._member(member_id).name for member_id in unplaced)
            self.notices.append(Notice(tell.UNPLACED, None, self.trip.id, {"names": names}))
        self.cabins.alerted = set(unplaced)

    # ----- looking ---------------------------------------------------------------------------------

    def _room_of(self, member_id: int) -> str | None:
        return self.cabins.plan[member_id][0] if member_id in self.cabins.plan else None

    def _member(self, member_id: int) -> Member:
        return self.record.member(member_id) or Member(member_id, "", "Former member", "", False, False)

    def _unplaced(self) -> list[int]:
        return [b.member_id for b in self.trip.going if b.member_id not in self.cabins.plan]

    def mates(self, member_id: int) -> list[dict]:
        """Who else is in the member's room, guests included, by first name and initial only."""
        room = self._room_of(member_id)
        mates = []
        for booking in self.trip.going:
            if booking.member_id == member_id or room is None or self._room_of(booking.member_id) != room:
                continue
            mates.append({"name": self._member(booking.member_id).short_name})
            if booking.guest_name:
                guest = Member(0, "", booking.guest_name, "", False)
                mates.append({"name": guest.short_name})
        return mates

    def view_for_member(self, viewer: Member) -> dict:
        if self.trip.cancelled or not self.trip.is_going(viewer.id):
            return {"room": None, "mates": []}
        return {"room": self._room_of(viewer.id), "mates": self.mates(viewer.id)}

    def view_for_organiser(self) -> dict:
        guests = {b.member_id: b.guest_name for b in self.trip.going}

        def person(member_id: int) -> dict:
            member = self._member(member_id)
            line = {"member_id": member_id, "name": member.name, "phone": member.phone}
            if guests.get(member_id):
                line["guest_name"] = guests[member_id]
            if member_id in self.cabins.needs_access:
                line["accessible"] = True
            if member_id in self.cabins.by_hand:
                line["placed_by_hand"] = True
            return line

        return {
            "rooms": [{"name": room.name, "beds": room.beds, "accessible": room.accessible,
                       "occupants": [person(b.member_id) for b in self.trip.going
                                     if self._room_of(b.member_id) == room.name]}
                      for room in self.cabins.rooms],
            "unplaced": [person(member_id) for member_id in self._unplaced()] if self.cabins.rooms else [],
            "together": [list(group) for group in self.cabins.together],
            "wishes": [{"member_id": m, "name": self._member(m).name, "with": list(addresses)}
                       for m, addresses in self.cabins.wishes.items() if addresses],
            "announced": self.cabins.announced,
            "announce_at": write_time(self.announce_at()),
        }

    def _refuse_if_frozen(self) -> None:
        if self.trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so its rooms cannot change.", "trip_cancelled")
        if self.trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so its rooms cannot change.", "trip_started")

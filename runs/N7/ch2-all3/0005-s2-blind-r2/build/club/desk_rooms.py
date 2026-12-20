"""The rooms desk: the room plan of a hut trip, as the web layer calls it.

Every method checks what it was asked before it changes anything, because a refused call is saved
as far as it went. The plan itself is worked out in `cabins.py`, and runs as the club works.
"""

from __future__ import annotations

from datetime import datetime

from . import cabins, checks
from .records import Trip
from .refusals import Refusal, bad_request, not_found


def _refuse_unless_open(trip: Trip, now: datetime) -> None:
    if trip.cancelled:
        raise Refusal(409, "This trip has been cancelled, so its rooms cannot be changed.", "trip_cancelled")
    if trip.has_started(now):
        raise Refusal(409, "This trip has started, so its rooms are fixed.", "trip_started")


class RoomsDesk:
    """Mixed into the club office."""

    def set_rooms(self, caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            _refuse_unless_open(trip, places.now)
            rooms = cabins.read_rooms(body)
            cabins.check_new_rooms(trip, rooms)
            trip.rooms = rooms
            places.replan.add(trip.id)
            self._log(places, organiser, "changed the rooms", trip=trip)
            return {}

    def set_bunkmates(self, caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._who(places, caller)
            trip = self._trip(trip_id)
            cabins.set_requests(trip, self.record, asker.id, body, self.settings.max_bunkmates)
            places.replan.add(trip.id)
            return {}

    def show_cabins(self, caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._who(places, caller)
            return cabins.cabins_view(self._trip(trip_id), self.record, viewer)

    def place_in_room(self, caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            _refuse_unless_open(trip, places.now)
            member_id = checks.whole_number(body, "member_id", "member number")
            room = body.get("room")
            if room is not None and not isinstance(room, str):
                raise bad_request("The room must be a room name, or null to lift the placement.", "room_bad")
            member = self.record.member(member_id)
            if member is None:
                raise not_found("member")
            cabins.place_by_hand(trip, member_id, room)
            self._log(places, organiser, "placed a member in a room", member=member, trip=trip)
            return {}

    def keep_together(self, caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            _refuse_unless_open(trip, places.now)
            member_ids = checks.member_ids(body, "member_ids", "people to keep together")
            if member_ids is None:
                raise bad_request("Please give the people to keep together.", "member_ids_required")
            cabins.join_together(trip, self.record, member_ids)
            self._log(places, organiser, "kept people together in a room", trip=trip)
            return {}

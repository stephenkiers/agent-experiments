"""The register: who actually turned up on a trip.

The marks live on the bookings (`Booking.present`, `Booking.guest_present`), so a booking that goes
takes its marks with it. The register never touches money.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from .records import Booking, Trip, same_name
from .refusals import Refusal, bad_request

if TYPE_CHECKING:
    from .office import Caller, ClubOffice

OPENS_BEFORE = timedelta(hours=2)


def register_counts(trip: Trip) -> tuple[int, int, int]:
    """(present, absent, unmarked) people on a trip, guests included."""
    counts = {True: 0, False: 0, None: 0}
    for booking in trip.going:
        counts[booking.present] += 1
        for guest in booking.guests:
            counts[guest.present] += 1
    return counts[True], counts[False], counts[None]


def _id_list(body: dict, name: str) -> list[int]:
    value = body.get(name, [])
    if not isinstance(value, list) or any(isinstance(i, bool) or not isinstance(i, int) for i in value):
        raise bad_request(f"{name} must be a list of member ids.", "register_bad")
    return list(dict.fromkeys(value))


def _guests_absent(body: dict) -> tuple[list[int], dict[int, list[str]]]:
    """`guests_absent`: member ids (all that member's guests), or {"member_id", "name"} for one guest."""
    value = body.get("guests_absent", [])
    if not isinstance(value, list):
        raise bad_request("guests_absent must be a list of member ids.", "register_bad")
    ids, named = [], {}
    for item in value:
        if isinstance(item, dict):
            member_id, name = item.get("member_id"), item.get("name")
            if (isinstance(member_id, bool) or not isinstance(member_id, int)
                    or not isinstance(name, str) or not name.strip()):
                raise bad_request("guests_absent can hold {\"member_id\": N, \"name\": \"...\"}.", "register_bad")
            named.setdefault(member_id, []).append(name)
        elif isinstance(item, bool) or not isinstance(item, int):
            raise bad_request("guests_absent must be a list of member ids.", "register_bad")
        else:
            ids.append(item)
    return list(dict.fromkeys(ids)), named


class RegisterDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def _allowed(self, places, caller: Caller, trip_id: int):
        viewer = self.office._who(places, caller)
        trip = self.office._trip(trip_id)
        if not (viewer.organiser or (trip.leader_id is not None and trip.leader_id == viewer.id)):
            raise Refusal(403, "Only an organiser or the trip's leader can use the register.", "register_not_yours")
        return trip

    def show(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            trip = self._allowed(places, caller, trip_id)
            record = places.record
            people = []
            for booking in trip.going:
                member = record.member(booking.member_id)
                people.append({"member_id": booking.member_id,
                               "name": member.shown_name if member else "Former member",
                               "guest_name": booking.guest_name,
                               "guests": [g.name for g in booking.guests],
                               "present": booking.present,
                               "guest_present": booking.guest_present,
                               "guests_present": [{"name": g.name, "present": g.present}
                                                  for g in booking.guests]})
            present, absent, unmarked = register_counts(trip)
            return {"people": people, "present": present, "absent": absent, "unmarked": unmarked}

    def mark(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            trip = self._allowed(places, caller, trip_id)
            if not isinstance(body, dict):
                raise bad_request("Send the register as an object with lists of member ids.", "register_bad")
            present, absent = _id_list(body, "present"), _id_list(body, "absent")
            guests_absent, absent_by_name = _guests_absent(body)
            with self.office._refusal_logged(places, self.office._who(places, caller), "marked a trip's register", trip=trip):
                if trip.cancelled:
                    raise Refusal(409, "This trip is cancelled, so it has no register.", "trip_cancelled")
                if places.now < trip.starts_at - OPENS_BEFORE:
                    raise Refusal(409, "The register opens 2 hours before the trip starts.", "register_not_open")
            bookings: dict[int, Booking] = {}
            for member_id in present + absent + guests_absent + list(absent_by_name):
                booking = trip.booking_of(member_id)
                if booking is None or booking not in trip.going:
                    raise bad_request(f"Member {member_id} is not going on this trip.", "register_not_going")
                bookings[member_id] = booking
            if set(present) & set(absent):
                raise bad_request("Somebody is in both present and absent.", "register_both")
            for member_id in guests_absent:
                if member_id not in present:
                    raise bad_request(f"Member {member_id} is in guests_absent but not in present.",
                                      "register_guest_bad")
                if not bookings[member_id].guest_name:
                    raise bad_request(f"Member {member_id} has no guest.", "register_guest_bad")
            for member_id, names in absent_by_name.items():
                if member_id not in present:
                    raise bad_request(f"Member {member_id} is in guests_absent but not in present.",
                                      "register_guest_bad")
                for name in names:
                    if bookings[member_id].guest_named(name) is None:
                        raise bad_request(f"Member {member_id} has no guest called {name}.", "register_guest_bad")
            organiser = self.office._who(places, caller)
            begun = self.office._begin(places)
            for member_id in present:
                booking = bookings[member_id]
                booking.present = True
                for guest in booking.guests:
                    guest.present = not (member_id in guests_absent or any(
                        same_name(guest.name, n) for n in absent_by_name.get(member_id, [])))
            for member_id in absent:
                booking = bookings[member_id]
                booking.present = False
                for guest in booking.guests:
                    guest.present = False
            self.office._log_if_changed(places, begun, organiser, "marked a trip's register", trip=trip)
            return {}


def register_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = RegisterDesk(office)
    return [("GET", r"/trips/(\d+)/register", lambda caller, body, query, trip_id: desk.show(caller, trip_id)),
            ("PUT", r"/trips/(\d+)/register", lambda caller, body, query, trip_id: desk.mark(caller, trip_id, body))]

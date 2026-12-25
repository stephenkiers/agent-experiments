"""The register: who actually turned up on a trip."""

from __future__ import annotations

from datetime import timedelta

from .records import Trip
from .refusals import Refusal, bad_request, organisers_only


def routes(office):
    return [
        ("PUT", r"/trips/(\d+)/register", lambda caller, body, query, trip_id: mark(office, caller, trip_id, body)),
        ("GET", r"/trips/(\d+)/register", lambda caller, body, query, trip_id: show(office, caller, trip_id)),
    ]


def guests_there(trip: Trip, member_id: int) -> list[tuple[str, bool]] | None:
    """Each guest and whether they are there; None for no guest or no mark."""
    booking = next((item for item in trip.going if item.member_id == member_id), None)
    mark = trip.register.get(member_id)
    if booking is None or not booking.guests or mark is None:
        return None
    here = mark["present"] if mark["guest"] is None else mark["guest"]
    away = {name.lower() for name in mark.get("guests_absent", [])}
    return [(name, here and name.lower() not in away) for name in booking.names]


def guest_there(trip: Trip, member_id: int):
    """True when at least one guest is there, False when none is, None for no guest or no mark."""
    found = guests_there(trip, member_id)
    return None if found is None else any(here for _, here in found)


def count_absent(trip: Trip) -> int:
    """People, guests included, marked absent."""
    total = 0
    for member_id, mark in trip.register.items():
        booking = next((item for item in trip.going if item.member_id == member_id), None)
        if booking is None:
            continue
        total += 0 if mark["present"] else 1
        total += sum(1 for _, here in guests_there(trip, member_id) or [] if not here)
    return total


def _guests_absent(body: dict, trip: Trip) -> tuple[list[int], dict[int, set[str]]]:
    """`guests_absent`: member numbers (all their guests) or {"member_id", "name"} (that one guest)."""
    value = body.get("guests_absent", [])
    message = ("guests_absent must be a list of members who are going on the trip, given by member number "
               "or as {member_id, name}.")
    if not isinstance(value, list):
        raise bad_request(message, "register_bad")
    whole, some = [], {}
    for item in value:
        if isinstance(item, dict):
            member_id, name = item.get("member_id"), item.get("name")
            if not isinstance(name, str) or not name.strip():
                raise bad_request(message, "register_bad")
        else:
            member_id, name = item, None
        if isinstance(member_id, bool) or not isinstance(member_id, int) or not trip.is_going(member_id):
            raise bad_request(message, "register_bad")
        if name is None:
            whole.append(member_id)
        else:
            some.setdefault(member_id, set()).add(name.strip().lower())
    for member_id in list(some):
        if member_id in whole:
            del some[member_id]
    return whole, some


def _ids(body: dict, key: str, trip: Trip) -> list[int]:
    value = body.get(key, [])
    message = f"{key} must be a list of members who are going on the trip, given by member number."
    if not isinstance(value, list):
        raise bad_request(message, "register_bad")
    for item in value:
        if isinstance(item, bool) or not isinstance(item, int) or not trip.is_going(item):
            raise bad_request(message, "register_bad")
    return value


def mark(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        who = office._who(book, caller)
        trip = office._trip(trip_id)
        if not who.organiser and trip.leader_id != who.id:
            raise organisers_only()
        present, absent = (_ids(body, key, trip) for key in ("present", "absent"))
        guests_absent, some_absent = _guests_absent(body, trip)
        if set(present) & set(absent):
            raise bad_request("Nobody can be both present and absent.", "register_both")
        for member_id in [*guests_absent, *some_absent]:
            booking = next(item for item in trip.going if item.member_id == member_id)
            if member_id not in present or not booking.guest_name:
                raise bad_request("A guest can only be marked absent along with their member being marked present, "
                                  "and only if they have a guest.", "guest_absent_bad")
        for member_id, names in some_absent.items():
            booking = next(item for item in trip.going if item.member_id == member_id)
            known = {name.lower() for name in booking.names}
            if any(name.lower() not in known for name in names):
                raise bad_request("That guest is not on this booking.", "guest_absent_bad")
        office._intend(book, who, "marked who turned up on a trip", trip=trip)
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so nobody can be marked.", "trip_cancelled")
        if book.now < trip.starts_at - timedelta(hours=2):
            raise Refusal(409, "The register opens 2 hours before the trip starts.", "register_not_open")
        before = {member_id: dict(one) for member_id, one in trip.register.items()}
        for member_id in present:
            booking = next(item for item in trip.going if item.member_id == member_id)
            trip.register[member_id] = {"present": True,
                                        "guest": (member_id not in guests_absent) if booking.guest_name else None}
            if member_id in some_absent:
                trip.register[member_id]["guests_absent"] = sorted(some_absent[member_id])
        for member_id in absent:
            booking = next(item for item in trip.going if item.member_id == member_id)
            trip.register[member_id] = {"present": False, "guest": False if booking.guest_name else None}
        if trip.register != before:
            office._did(book, who, "marked who turned up on a trip", trip=trip)
        return {}


def show(office, caller, trip_id: int) -> dict:
    with office._work() as book:
        who = office._who(book, caller)
        trip = office._trip(trip_id)
        if not who.organiser and trip.leader_id != who.id:
            raise organisers_only()
        people, here, gone, unmarked = [], 0, 0, 0
        for item in trip.going:
            person = office.record.member(item.member_id)
            mark = trip.register.get(item.member_id)
            guest = guest_there(trip, item.member_id)
            each = guests_there(trip, item.member_id)
            people.append({"member_id": item.member_id, "name": person.name if person else "Former member",
                           "guest_name": item.guest_name or None, "guests": item.names,
                           "present": None if mark is None else mark["present"], "guest_present": guest,
                           "guests_present": [{"name": name, "present": here}
                                              for name, here in (each if each is not None
                                                                 else [(n, None) for n in item.names])]})
            states = [None if mark is None else mark["present"]]
            if item.guests:
                states.extend(here for _, here in each) if each is not None else states.extend(None for _ in item.guests)
            for state in states:
                if state is None:
                    unmarked += 1
                elif state:
                    here += 1
                else:
                    gone += 1
        return {"people": people, "present": here, "absent": gone, "unmarked": unmarked}

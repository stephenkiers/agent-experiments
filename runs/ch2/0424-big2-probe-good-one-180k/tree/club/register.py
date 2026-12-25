"""The register of who turned up: marks on the bookings of people going."""

from __future__ import annotations

from .records import Booking, Trip
from .refusals import bad_request


def guests_present(booking: Booking) -> list[dict]:
    return [{"name": g.name, "present": None if booking.present is None else booking.present and not g.absent}
            for g in booking.guests]


def guest_present(booking: Booking) -> bool | None:
    """True if at least one guest was there; None with no guest or an unmarked booking."""
    if not booking.guests or booking.present is None:
        return None
    return any(g["present"] for g in guests_present(booking))


def counts(trip: Trip) -> dict[str, int]:
    found = {"present": 0, "absent": 0, "unmarked": 0}
    for booking in trip.going:
        marks = [booking.present] + [g["present"] for g in guests_present(booking)]
        for mark in marks:
            found["unmarked" if mark is None else "present" if mark else "absent"] += 1
    return found


def check_lists(trip: Trip, body: dict) -> tuple[list[int], list[int], list[int | tuple[int, str]]]:
    lists = []
    for key in ("present", "absent", "guests_absent"):
        value = body.get(key, [])
        if not isinstance(value, list):
            raise bad_request(f"{key} must be a list of member numbers.", f"{key}_bad")
        if key == "guests_absent":
            lists.append(_guests_absent(trip, value))
            continue
        if any(isinstance(m, bool) or not isinstance(m, int) for m in value):
            raise bad_request(f"{key} must be a list of member numbers.", f"{key}_bad")
        lists.append(list(dict.fromkeys(value)))
    present, absent, guests_absent = lists
    for member_id in present + absent + [g if isinstance(g, int) else g[0] for g in guests_absent]:
        if not trip.is_going(member_id):
            raise bad_request("Only people going on the trip can be marked.", "not_going")
    if set(present) & set(absent):
        raise bad_request("Nobody can be both present and absent.", "present_and_absent")
    for entry in guests_absent:
        member_id = entry if isinstance(entry, int) else entry[0]
        if member_id not in present:
            raise bad_request("A guest can be absent only with a member marked present in the same call.",
                              "guest_absent_bad")
        booking = trip.booking_of(member_id)
        if not booking.guests:
            raise bad_request("That member has no guest.", "guest_absent_bad")
        if not isinstance(entry, int) and booking.guest_named(entry[1]) is None:
            raise bad_request("That member has no guest of that name.", "guest_absent_bad")
    return present, absent, guests_absent


def _guests_absent(trip: Trip, value: list) -> list:
    """Member numbers (all that member's guests) or {"member_id", "name"} (one guest)."""
    found: list = []
    for item in value:
        if isinstance(item, dict):
            member_id, name = item.get("member_id"), item.get("name")
            if isinstance(member_id, bool) or not isinstance(member_id, int) or not isinstance(name, str):
                raise bad_request("guests_absent must be member numbers or objects with member_id and name.",
                                  "guests_absent_bad")
            entry = (member_id, name.strip())
        elif isinstance(item, int) and not isinstance(item, bool):
            entry = item
        else:
            raise bad_request("guests_absent must be member numbers or objects with member_id and name.",
                              "guests_absent_bad")
        if entry not in found:
            found.append(entry)
    return found


def mark(trip: Trip, present: list[int], absent: list[int], guests_absent: list) -> None:
    for member_id in present:
        booking = trip.booking_of(member_id)
        booking.present = True
        booking.guest_absent = False
        for entry in guests_absent:
            if entry == member_id:
                booking.guest_absent = True
            elif not isinstance(entry, int) and entry[0] == member_id:
                booking.guest_named(entry[1]).absent = True
    for member_id in absent:
        booking = trip.booking_of(member_id)
        booking.present = False
        booking.guest_absent = False


def no_shows(trip: Trip) -> int:
    return counts(trip)["absent"]

"""Club kit to borrow on a trip: what there is, who has what, and giving it back."""

from __future__ import annotations

from .records import ClubRecord, Trip
from .refusals import Refusal


def entries(trip: Trip) -> list[dict]:
    return [{"name": item["name"], "count": item["count"], "free": trip.kit_free(item)} for item in trip.kit]


def check_change(trip: Trip, new_kit: list[dict]) -> None:
    """A new list may not leave less of an item than is taken, nor drop an item somebody has."""
    wanted = {trip.kit_key(item["name"]): item["count"] for item in new_kit}
    for key, who in trip.kit_taken.items():
        taken = sum(who.values())
        if taken and (key not in wanted or wanted[key] < taken):
            raise Refusal(409, "Some of that kit is already taken, so there cannot be less of it.", "kit_in_use")


def replace(trip: Trip, new_kit: list[dict]) -> None:
    trip.kit = [dict(item) for item in new_kit]
    keys = {trip.kit_key(item["name"]) for item in new_kit}
    trip.kit_taken = {key: who for key, who in trip.kit_taken.items() if key in keys and who}


def count_of(trip: Trip, name: str, member_id: int) -> int:
    return trip.kit_taken.get(trip.kit_key(name), {}).get(member_id, 0)


def set_count(trip: Trip, name: str, member_id: int, count: int) -> None:
    who = trip.kit_taken.setdefault(trip.kit_key(name), {})
    if count:
        who[member_id] = count
    else:
        who.pop(member_id, None)
    if not who:
        del trip.kit_taken[trip.kit_key(name)]


def free_what_is_not_wanted(record: ClubRecord, now=None) -> None:
    """Whoever is not going (or has left the club) keeps no kit; a guest who is gone takes their share."""
    for trip in record.trips.values():
        if now is not None and trip.has_started(now) and not trip.cancelled:
            continue    # what was taken stays on the record until it is brought back
        for key in list(trip.kit_taken):
            who = trip.kit_taken[key]
            for member_id in list(who):
                booking = next((b for b in trip.going if b.member_id == member_id), None)
                member = record.member(member_id)
                if booking is None and member_id in trip.kept and member is not None and member.active:
                    continue    # kept for them for a while
                if booking is None or member is None or not member.active:
                    del who[member_id]
                else:
                    who[member_id] = min(who[member_id], booking.seats)
            if not who:
                del trip.kit_taken[key]


def sheet_line(trip: Trip) -> str | None:
    if not trip.kit:
        return None
    def counted(name: str) -> int:
        return sum(count for member_id, count in trip.kit_taken.get(trip.kit_key(name), {}).items()
                   if trip.is_going(member_id))

    parts = [f"{item['name']} {counted(item['name'])}" for item in trip.kit if counted(item["name"])]
    return "Kit: " + (", ".join(parts) or "none")

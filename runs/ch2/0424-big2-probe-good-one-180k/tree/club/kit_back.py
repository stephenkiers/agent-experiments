"""Did the kit come back? What somebody took on a trip, less what they brought back or lost, is out."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from . import notices as tell
from .clock import member_zone, trip_date_in
from .notices import Notice
from .records import Trip


def _count(held: dict, trip: Trip, name: str, member_id: int) -> int:
    return held.get(trip.kit_key(name), {}).get(member_id, 0)


def taken(trip: Trip, name: str, member_id: int) -> int:
    return _count(trip.kit_taken, trip, name, member_id)


def returned(trip: Trip, name: str, member_id: int) -> int:
    return _count(trip.kit_returned, trip, name, member_id)


def lost(trip: Trip, name: str, member_id: int) -> int:
    return _count(trip.kit_lost, trip, name, member_id)


def out(trip: Trip, name: str, member_id: int, now: datetime) -> int:
    """Before the trip starts nothing is out."""
    if not trip.has_started(now) or trip.cancelled:
        return 0
    return max(0, taken(trip, name, member_id) - returned(trip, name, member_id) - lost(trip, name, member_id))


def _put(held: dict, trip: Trip, name: str, member_id: int, count: int) -> None:
    key = trip.kit_key(name)
    if count:
        held.setdefault(key, {})[member_id] = count
    else:
        held.get(key, {}).pop(member_id, None)
        if key in held and not held[key]:
            del held[key]


def set_returned(trip: Trip, name: str, member_id: int, count: int) -> None:
    _put(trip.kit_returned, trip, name, member_id, count)


def add_lost(trip: Trip, name: str, member_id: int, count: int) -> None:
    _put(trip.kit_lost, trip, name, member_id, lost(trip, name, member_id) + count)


def rows(trip: Trip, now: datetime) -> list[tuple[int, str, int]]:
    """(member id, item, count) still out, in sign-up order, then the order of the trip's list."""
    order = {booking.member_id: place for place, booking in enumerate(trip.going)}
    people = sorted({m for who in trip.kit_taken.values() for m in who}, key=lambda m: (order.get(m, len(order)), m))
    found = []
    for member_id in people:
        for item in trip.kit:
            count = out(trip, item["name"], member_id, now)
            if count:
                found.append((member_id, item["name"], count))
    return found


def last_day(trip: Trip, zone):
    return trip_date_in(trip, zone) + timedelta(days=max(1, trip.days) - 1)


def send_late(places) -> None:
    """Once for a trip and a member, when the days the club allows after the trip are over."""
    days = places.settings.kit_back_days
    if days is None:
        return
    for trip in places.record.trips.values():
        if trip.cancelled or not trip.has_started(places.now) or not trip.kit_taken:
            continue
        mine: dict[int, list[tuple[str, int]]] = {}
        for member_id, name, count in rows(trip, places.now):
            mine.setdefault(member_id, []).append((name, count))
        for member_id, things in mine.items():
            member = places.record.member(member_id)
            if member is None or member_id in trip.kit_late_told or not member.active or member.forgotten:
                continue
            zone = member_zone(member, places.settings.zone)
            over = last_day(trip, zone) + timedelta(days=days + 1)
            if places.now < datetime.combine(over, time(0, 0), tzinfo=zone):
                continue
            trip.kit_late_told.append(member_id)
            places.notices.append(Notice(tell.KIT_LATE, member_id, trip.id, {
                "kit_lines": "\n".join(f"{name}: {count}" for name, count in things)}))

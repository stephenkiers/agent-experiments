"""Walks done: the trips that count in a member's history, and what a trip asks of newcomers."""

from __future__ import annotations

from datetime import datetime

from .checks import GRADES, bad_request
from .records import ClubRecord, Trip


def read_needs_trips(body: dict, key: str = "needs_trips") -> int:
    """A whole number, 0 or more."""
    value = body.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise bad_request("The walks needed must be a whole number, 0 or more.", f"{key}_bad")
    return value


def read_needs_trips_grade(body: dict, key: str = "needs_trips_grade") -> str | None:
    value = body.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or value not in GRADES:
        raise bad_request("The grade of walks needed must be easy, moderate or hard, or null for none.", f"{key}_bad")
    return value


def walks_done(record: ClubRecord, member_id: int, now: datetime, grade: str | None = None) -> int:
    """Walks that count in the member's history (all years); only this grade or harder when given."""
    wanted = GRADES.index(grade) if grade else 0
    count = 0
    for trip in record.trips.values():
        if trip.cancelled or not trip.has_started(now) or not trip.is_going(member_id):
            continue
        booking = trip.booking_of(member_id)
        if booking is None or booking.present is False:
            continue
        if grade and (trip.grade is None or GRADES.index(trip.grade) < wanted):
            continue
        count += 1
    return count


def walks_missing(record: ClubRecord, trip: Trip, member_id: int, now: datetime) -> int:
    if not trip.needs_trips:
        return 0
    return max(0, trip.needs_trips - walks_done(record, member_id, now, trip.needs_trips_grade))

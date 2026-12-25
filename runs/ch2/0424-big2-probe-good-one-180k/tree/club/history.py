"""The walks a member has done: trips that started, were not cancelled, and had them going."""

from __future__ import annotations

import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from datetime import tzinfo

from . import feedback
from .clock import trip_date, write_time
from .records import ClubRecord, Member
from .refusals import bad_request


def check_year(query: dict | None) -> str | None:
    if not query or "year" not in query:
        return None
    value = query["year"][0]
    if not re.fullmatch(r"[0-9]{4}", value):
        raise bad_request("The year must be four figures, such as 2027.", "bad_year")
    return value


_RANK = {"easy": 1, "moderate": 2, "hard": 3}


def walks_done(record: ClubRecord, member: Member, now: datetime, at_least_grade: str | None = None) -> int:
    """The walks that count in the member's history, all years; with a grade, only that grade or harder."""
    count = 0
    for trip in record.trips.values():
        if trip.cancelled or not trip.has_started(now):
            continue
        booking = next((b for b in trip.going if b.member_id == member.id), None)
        if booking is None or booking.present is False:
            continue
        if at_least_grade is not None and _RANK.get(trip.grade, 0) < _RANK[at_least_grade]:
            continue
        count += 1
    return count


def walks_missing(record: ClubRecord, member: Member, trip, now: datetime) -> int:
    if trip.needs_trips <= 0:
        return 0
    return max(0, trip.needs_trips - walks_done(record, member, now, trip.needs_trips_grade))


def history_of(record: ClubRecord, member: Member, viewer: Member, zone: tzinfo, now: datetime,
               year: str | None) -> dict:
    rows = []
    for trip in record.trips.values():
        if trip.cancelled or not trip.has_started(now):
            continue
        booking = next((b for b in trip.going if b.member_id == member.id), None)
        if booking is None:
            continue
        date = trip_date(trip, member, zone).isoformat()
        if year is not None and not date.startswith(year + "-"):
            continue
        leader = record.member(trip.leader_id) if trip.leader_id is not None else None
        if leader is None:
            leader_name = None
        else:
            leader_name = leader.name if viewer.organiser or viewer.id == leader.id else leader.short_name
        rows.append((trip, {"id": trip.id, "title": trip.title, "starts_at": write_time(trip.starts_at),
                            "date": date, "grade": trip.grade, "distance_km": trip.distance_km,
                            "leader_name": leader_name, "guest_name": booking.guest_name, "guests": booking.guest_names,
                            "present": booking.present,
                            "stars": feedback.stars_of(trip, member)}))
    rows.sort(key=lambda row: (row[0].starts_at, row[0].id), reverse=True)
    counted = [(trip, entry) for trip, entry in rows if entry["present"] is not False]
    total = sum((Decimal(str(trip.distance_km)) for trip, _ in counted if trip.distance_km), Decimal(0))
    distance = float(total.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    return {"trips": [entry for _, entry in rows], "count": len(counted), "distance_km": distance or 0}

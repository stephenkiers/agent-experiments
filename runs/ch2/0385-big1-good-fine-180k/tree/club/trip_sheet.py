"""The trip sheet: what the leaders need at the meeting point, and when it is due.

Both the day and the hour are the club's own, whoever reads the sheet.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from .clock import club_time_text
from .records import ClubRecord, Trip
from .settings import ClubSettings


def sheet_time(trip: Trip, settings: ClubSettings) -> datetime | None:
    """When the sheet is due: `trip_sheet_hour`:00 on the club's day before the trip's day."""
    hour = settings.trip_sheet_hour
    if hour is None:
        return None
    zone = settings.zone
    day = trip.starts_at.astimezone(zone).date() - timedelta(days=1)
    local = datetime(day.year, day.month, day.day, hour, tzinfo=zone)
    return local.astimezone(trip.starts_at.tzinfo)


def sheet_is_due(trip: Trip, settings: ClubSettings, now: datetime) -> bool:
    """Due once, for a trip still to happen and not cancelled, whose date was set before the sheet time."""
    due = sheet_time(trip, settings)
    if due is None or trip.sheet_sent or trip.cancelled or trip.has_started(now):
        return False
    if trip.scheduled_at is not None and trip.scheduled_at >= due:
        return False
    return now >= due


def sheet_text(record: ClubRecord, trip: Trip, settings: ClubSettings) -> str:
    point = trip.meeting_point or "not yet set"
    lines = [trip.title, f"Time: {club_time_text(trip.starts_at, settings.zone)}",
             f"Meeting point: {point}", ""]
    diets: dict[str, int] = {}
    allergies: set[str] = set()
    for booking in trip.going:
        member = record.member(booking.member_id)
        own = record.diets.get(booking.member_id)
        name = member.name if member else f"Member {booking.member_id}"
        if booking.guest_name:
            name += f" + {booking.guest_name}"
        room = trip.hut.assigned.get(booking.member_id) if trip.hut else None
        lines.append(f"{name}: {room or 'no room'}")
        eaters = [(own.diet if own else "none", own.allergies if own else [])]
        if booking.guest_name:
            eaters.append((booking.guest_diet, booking.guest_allergies))
        for diet, found in eaters:
            diet = (diet or "none").strip() or "none"
            diets[diet] = diets.get(diet, 0) + 1
            allergies.update(a.strip().lower() for a in found if a.strip())
    counts = ", ".join(f"{diet} {number}" for diet, number in sorted(diets.items())) or "none 0"
    lines += ["", f"Diets: {counts}", f"Allergies: {', '.join(sorted(allergies)) or 'none'}"]
    return "\n".join(lines) + "\n"

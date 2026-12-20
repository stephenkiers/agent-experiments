"""The trip sheet: what the contacts need at the meeting point, and when it is due to be sent."""

from __future__ import annotations

from datetime import datetime, timedelta

from .meal_records import Diet
from .records import ClubRecord, Trip
from .settings import ClubSettings


def sheet_time(trip: Trip, settings: ClubSettings) -> datetime | None:
    """`trip_sheet_hour`:00 the day before the trip's date, both in the club's zone; None if never."""
    if settings.trip_sheet_hour is None:
        return None
    try:
        day = trip.starts_at.astimezone(settings.zone).date() - timedelta(days=1)
        local = datetime(day.year, day.month, day.day, settings.trip_sheet_hour, tzinfo=settings.zone)
        return local.astimezone(trip.starts_at.tzinfo)
    except OverflowError:  # a start at the very edge of the calendar has no day before
        return None


def sheet_is_due(trip: Trip, settings: ClubSettings, now: datetime) -> bool:
    """Once per trip, and never for a trip created or moved after its sheet time."""
    if trip.sheet_sent or trip.cancelled:
        return False
    due = sheet_time(trip, settings)
    if due is None or now < due:
        return False
    return trip.time_set_at is None or trip.time_set_at <= due


def sheet_fields(record: ClubRecord, trip: Trip) -> dict:
    """The people going in sign-up order, then their diets and allergies, never saying whose."""
    rooms = trip.hut.assigned if trip.hut else {}
    lines, diets, allergies = [], {}, set()
    for booking in trip.going:
        own = record.diets.get(booking.member_id) or Diet()
        eating = [(own.diet, own.allergies)]
        name = record.member(booking.member_id).name
        if booking.guest_name:
            name = f"{name} + {booking.guest_name}"
            eating.append((booking.guest_diet, booking.guest_allergies))
        lines.append(f"{name}, {rooms.get(booking.member_id) or 'no room'}")
        for diet, words in eating:
            diets[diet] = diets.get(diet, 0) + 1
            allergies.update(words)
    return {
        "meeting_point": trip.meeting_point or "not set",
        "people": "\n".join(lines) or "Nobody is going yet.",
        "diets": ", ".join(f"{diet} {count}" for diet, count in sorted(diets.items())) or "none",
        "allergies": ", ".join(sorted(allergies)) or "none",
    }

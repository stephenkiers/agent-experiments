"""The trip sheet: one mail to a trip's contacts the evening before, and the same text on request."""

from __future__ import annotations

from datetime import datetime, timedelta

from . import notices as tell
from .clock import club_time_text
from .dates import local_date
from .meal_settings import NO_DIET
from .notices import Notice
from .places import TripPlaces
from .records import ClubRecord, Trip
from .settings import ClubSettings


def sheet_time(trip: Trip, settings: ClubSettings) -> datetime | None:
    """`trip_sheet_hour` o'clock in the club's zone on the day before the trip's date (the club's date)."""
    if settings.trip_sheet_hour is None:
        return None
    day = local_date(trip.starts_at, None, settings) - timedelta(days=1)
    return datetime(day.year, day.month, day.day, settings.trip_sheet_hour, tzinfo=settings.zone)


def sheet_text(record: ClubRecord, trip: Trip, settings: ClubSettings) -> str:
    people = []
    diets: dict[str, int] = {}
    allergies: set[str] = set()
    hut = trip.hut
    for booking in trip.going:
        member = record.member(booking.member_id)
        name = member.name if member else "Former member"
        room = hut.assigned.get(booking.member_id) if hut else None
        who = f"{name} + {booking.guest_name}" if booking.guest_name else name
        people.append(f"{who}: {room or 'no room'}")
        own = record.diets.get(booking.member_id)
        eating = [(own.diet if own else NO_DIET, own.allergies if own else [])]
        if booking.guest_name:
            eating.append((booking.guest_diet or NO_DIET, booking.guest_allergies))
        for diet, found in eating:
            diets[diet] = diets.get(diet, 0) + 1
            allergies.update(found)
    lines = [trip.title,
             f"Time: {club_time_text(trip.starts_at, settings.zone)}",
             f"Meeting point: {trip.meeting_point or 'not set'}",
             "Going:"]
    lines += people or ["nobody"]
    lines.append("Diets: " + (", ".join(f"{diet} {diets[diet]}" for diet in sorted(diets)) or "none"))
    lines.append("Allergies: " + (", ".join(sorted(allergies)) or "none"))
    return "\n".join(lines)


def send_due_sheet(trip: Trip, places: TripPlaces) -> None:
    """Once per trip, when its sheet time comes (never for a trip made or moved after that time)."""
    if trip.sheet_sent or trip.cancelled:
        return
    due = sheet_time(trip, places.settings)
    if due is None or places.now < due:
        return
    if trip.scheduled_at is not None and trip.scheduled_at > due:
        return
    trip.sheet_sent = True
    places.notices.append(Notice(tell.TRIP_SHEET, None, trip.id,
                                 {"sheet": sheet_text(places.record, trip, places.settings)}))

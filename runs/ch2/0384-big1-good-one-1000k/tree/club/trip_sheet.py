"""The trip sheet: what the leaders need at the meeting point, sent to a trip's contacts the evening
before and shown to organisers on request."""

from __future__ import annotations

from datetime import datetime, timedelta

from .clock import club_time_text
from .meal_records import Diet
from .records import ClubRecord, Member, Trip
from .settings import ClubSettings
from .zones import local_date, zone_of


def sheet_time(trip: Trip, settings: ClubSettings) -> datetime | None:
    """The sheet's hour on the day before the trip's date, both in the club's time zone."""
    if settings.trip_sheet_hour is None:
        return None
    zone = settings.zone
    day = local_date(trip.starts_at, zone) - timedelta(days=1)
    return datetime(day.year, day.month, day.day, settings.trip_sheet_hour, tzinfo=zone).astimezone(
        trip.starts_at.tzinfo)


def sheet_text(record: ClubRecord, trip: Trip, settings: ClubSettings, reader: Member | None) -> str:
    """The body of the sheet; times are written the way `reader` reads them."""
    zone = zone_of(reader, settings)
    label = reader.timezone if reader is not None and reader.timezone else None
    hut = trip.hut
    lines = [trip.title, club_time_text(trip.starts_at, zone, label), f"Meeting point: {trip.meeting_point}", ""]
    diets: dict[str, int] = {}
    allergies: set[str] = set()
    for booking in trip.going:
        member = record.member(booking.member_id)
        own = record.diets.get(booking.member_id) or Diet()
        diets[own.diet] = diets.get(own.diet, 0) + 1
        allergies.update(own.allergies)
        name = member.name if member else "Former member"
        if booking.guest_name:
            name += f" + {booking.guest_name}"
            diets[booking.guest_diet] = diets.get(booking.guest_diet, 0) + 1
            allergies.update(booking.guest_allergies)
        room = hut.assigned.get(booking.member_id) if hut is not None else None
        lines.append(f"{name} - {room or 'no room'}")
    lines.append("")
    lines.append("Diets: " + ", ".join(f"{diet} {diets[diet]}" for diet in sorted(diets)))
    lines.append("Allergies: " + (", ".join(sorted(allergies)) if allergies else "none"))
    return "\n".join(lines)

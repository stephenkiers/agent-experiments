"""The trip sheet: one mail to the trip's contacts the evening before, with who is going and where
they sleep. Hour and day are the club's, whoever reads it."""

from __future__ import annotations

from datetime import datetime, timedelta

from . import notices as tell
from .notices import Notice
from .records import ClubRecord, Trip
from .zones import at_hour, time_text


def sheet_time(trip: Trip, settings) -> datetime | None:
    """When the sheet is due: the set hour on the day before the trip's date, in the club's zone."""
    if settings.trip_sheet_hour is None:
        return None
    day = trip.starts_at.astimezone(settings.zone).date() - timedelta(days=1)
    return at_hour(day, settings.trip_sheet_hour, None, settings)


def skip_if_late(trip: Trip, places) -> None:
    """A trip made, or moved, after its sheet time never gets a sheet."""
    due = sheet_time(trip, places.settings)
    if due is not None and places.now > due:
        trip.sheet_sent = True


def send_trip_sheets(places) -> None:
    for trip in places.record.trips.values():
        if trip.sheet_sent or trip.cancelled:
            continue
        due = sheet_time(trip, places.settings)
        if due is None or places.now < due or trip.has_started(places.now):
            continue
        trip.sheet_sent = True
        places.notices.append(Notice(tell.TRIP_SHEET, None, trip.id,
                                     {"sheet": sheet_text(places.record, places.settings, trip)}))


def sheet_text(record: ClubRecord, settings, trip: Trip) -> str:
    hut = trip.hut
    lines = [trip.title, time_text(trip.starts_at, None, settings),
             f"Meeting point: {trip.meeting_point or 'not set'}", "", f"Going: {len(trip.going)}"]
    diets: dict[str, int] = {}
    allergies: set[str] = set()
    for booking in trip.going:
        member = record.member(booking.member_id)
        name = member.name if member else "Former member"
        if booking.guest_name:
            name += f" + {booking.guest_name}"
        room = hut.assigned.get(booking.member_id) if hut else None
        lines.append(f"{name}: {room or 'no room'}")
        own = record.diets.get(booking.member_id)
        people = [(own.diet if own else "none", own.allergies if own else [])]
        if booking.guest_name:
            people.append((booking.guest_diet, booking.guest_allergies))
        for diet, words in people:
            diets[diet] = diets.get(diet, 0) + 1
            allergies.update(str(word).strip().lower() for word in words if str(word).strip())
    lines.append("")
    lines.append("Diets: " + (", ".join(f"{diet} {count}" for diet, count in sorted(diets.items())) or "none"))
    lines.append("Allergies: " + (", ".join(sorted(allergies)) or "none"))
    return "\n".join(lines)

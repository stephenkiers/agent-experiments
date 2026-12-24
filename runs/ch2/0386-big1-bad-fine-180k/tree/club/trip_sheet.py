"""The trip sheet: one mail to a trip's contacts on the evening before, and the same text on request.

The sheet falls due at `trip_sheet_hour` o'clock in the club's time zone on the day before the trip's
date (also in the club's time zone). It is sent once per trip, never for a cancelled trip, and never
for a trip created or moved after its sheet time had already passed.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from . import notices as tell
from .meal_settings import NO_DIET
from .notices import Notice
from .records import ClubRecord, Diet, Trip
from .trip_views import TripPlaces


def sheet_time(trip: Trip, places: TripPlaces) -> datetime | None:
    """When this trip's sheet falls due (None when the club sends no sheets)."""
    hour = places.settings.trip_sheet_hour
    if hour is None:
        return None
    zone = places.settings.zone
    day = trip.starts_at.astimezone(zone).date() - timedelta(days=1)
    return datetime(day.year, day.month, day.day, hour, tzinfo=zone).astimezone(trip.starts_at.tzinfo)


def send_trip_sheets(places: TripPlaces) -> None:
    for trip in places.record.trips.values():
        if trip.sheet_sent or not trip.is_open(places.now):
            continue
        due = sheet_time(trip, places)
        if due is None or places.now < due:
            continue
        if trip.sheet_basis is not None and trip.sheet_basis > due:
            continue  # made or moved after its sheet time: no sheet for it
        trip.sheet_sent = True
        places.notices.append(Notice(tell.TRIP_SHEET, None, trip.id, sheet_details(places.record, trip),
                                     to_contacts=True))


def note_made_or_moved(trip: Trip, places: TripPlaces) -> None:
    """Remember when the trip was created or last given a new start time."""
    trip.sheet_basis = places.now


def sheet_details(record: ClubRecord, trip: Trip) -> dict:
    lines = []
    diets: dict[str, int] = {}
    allergies: set[str] = set()

    def count(diet: str | None, own_allergies) -> None:
        name = (diet or NO_DIET).strip() or NO_DIET
        diets[name] = diets.get(name, 0) + 1
        for allergy in own_allergies:
            word = str(allergy).strip().lower()
            if word and word != "none":
                allergies.add(word)

    for booking in trip.going:
        member = record.member(booking.member_id)
        line = member.name if member is not None else f"Member {booking.member_id}"
        if booking.guest_name:
            line += f" + {booking.guest_name}"
        room = trip.hut.assigned.get(booking.member_id) if trip.hut is not None else None
        lines.append(f"{line}: {room or 'no room'}")
        own = record.diets.get(booking.member_id) or Diet()
        count(own.diet, own.allergies)
        if booking.guest_name:
            count(booking.guest_diet, booking.guest_allergies)
    return {
        "meeting_point": trip.meeting_point or "not set",
        "people_lines": "\n".join(lines) if lines else "Nobody is going yet.",
        "diets": ", ".join(f"{name} {diets[name]}" for name in sorted(diets)) or "nobody",
        "allergies": ", ".join(sorted(allergies)) or "none",
    }

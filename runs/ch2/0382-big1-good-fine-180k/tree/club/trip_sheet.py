"""The trip sheet: what the leaders need at the meeting point, and when it is mailed to them."""

from __future__ import annotations

from datetime import datetime, timedelta, tzinfo

from .meal_records import Diet
from .records import ClubRecord, Trip


def sheet_time(trip: Trip, hour: int, zone: tzinfo) -> datetime | None:
    """`hour`:00 on the day before the trip's date, both on the club's calendar and clock.
    None for a date at the very edge of the calendar, which has no day before."""
    try:
        day = trip.starts_at.astimezone(zone).date() - timedelta(days=1)
        local = datetime(day.year, day.month, day.day, hour, tzinfo=zone)
        return local.astimezone(trip.starts_at.tzinfo)
    except OverflowError:
        return None


def sheet_fields(record: ClubRecord, trip: Trip) -> dict:
    """The parts of the sheet about the meeting point and the people going, guests included."""
    lines, diets, allergies = [], {}, set()
    rooms = trip.hut.assigned if trip.hut else {}
    for booking in trip.going:  # sign-up order
        member = record.member(booking.member_id)
        name = member.name if member else "Former member"
        own = record.diets.get(booking.member_id) or Diet()
        eating = [(own.diet, own.allergies)]
        if booking.guest_name:
            name += f" + {booking.guest_name}"
            eating.append((booking.guest_diet, booking.guest_allergies))
        lines.append(f"{name}, {rooms.get(booking.member_id) or 'no room'}")
        for diet, found in eating:
            diets[diet] = diets.get(diet, 0) + 1
            allergies.update(found)
    return {
        "meeting_point": trip.meeting_point or "not set",
        "lines": "\n".join(lines) or "Nobody is going yet.",
        "diets": ", ".join(f"{diet} {count}" for diet, count in sorted(diets.items())) or "nobody going",
        "allergies": ", ".join(sorted(allergies)) or "none",
    }

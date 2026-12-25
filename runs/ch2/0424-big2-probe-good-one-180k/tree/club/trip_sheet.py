"""The trip sheet: one text for the contacts with everything needed at the meeting point."""

from __future__ import annotations

from datetime import datetime, timedelta

from . import duties
from .clock import club_time_text, trip_date_in, trip_time_text
from .kit_desk import sheet_line
from .meal_records import Diet
from .records import ClubRecord, Trip
from .settings import ClubSettings


def sheet_time(trip: Trip, settings: ClubSettings) -> datetime | None:
    """`trip_sheet_hour` o'clock in the club's zone on the day before the trip's date (club zone)."""
    if settings.trip_sheet_hour is None:
        return None
    zone = settings.zone
    day = trip_date_in(trip, zone) - timedelta(days=1)
    return datetime(day.year, day.month, day.day, settings.trip_sheet_hour, tzinfo=zone).astimezone(trip.starts_at.tzinfo)


def sheet_text(record: ClubRecord, trip: Trip, settings: ClubSettings, viewer=None) -> str:
    """`viewer` None means the contacts (full names). A viewer who is not an organiser sees the short
    forms of other names, and no rooms while the rooms are held."""
    plain = viewer is not None and not viewer.organiser
    when, label = trip_time_text(trip, trip.starts_at, settings.zone)
    lines = [trip.title, when + label,
             f"Meeting point: {trip.meeting_point or 'not set'}", "", "Going:"]
    diets: dict[str, int] = {}
    allergies: set[str] = set()
    for booking in trip.going:
        member = record.member(booking.member_id)
        name = member.name if member else "A former member"
        if member and plain and member.id != viewer.id:
            name = member.short_name
        if booking.guest_name:
            name += f" + {booking.guest_name}"
        room = trip.hut.assigned.get(booking.member_id) if trip.hut and not (plain and trip.hut.held) else None
        lines.append(f"{name}: {'no bed needed' if not booking.bed else room or 'no room'}")
        own = record.diets.get(booking.member_id) or Diet()
        diets[own.diet] = diets.get(own.diet, 0) + 1
        allergies.update(own.allergies)
        for guest in booking.guests:
            diets[guest.diet] = diets.get(guest.diet, 0) + 1
            allergies.update(guest.allergies)
    counts = ", ".join(f"{diet} {count}" for diet, count in sorted(diets.items(), key=lambda i: (-i[1], i[0])))
    lines += ["", f"Diets: {counts}", f"Allergies: {', '.join(sorted(allergies)) or 'none'}"]
    kit = sheet_line(trip)
    if kit:
        lines.append(kit)
    lines += duties.sheet_lines(record, trip, viewer)
    return "\n".join(lines)

"""The trip sheet: what the leaders need at the meeting point, and when it is mailed to them."""

from __future__ import annotations

from datetime import datetime, timedelta

from .clock import club_time_text
from .duties import duty_sheet_lines
from .kit import kit_sheet_line
from .meal_records import Diet
from .meal_rules import diet_counts, eaters_going
from .records import ClubRecord, Member, Trip
from .settings import ClubSettings


def sheet_due(trip: Trip, settings: ClubSettings) -> datetime | None:
    """`trip_sheet_hour`:00 on the day before the trip's date, both in the club's time zone.

    None if no sheet is to be sent: the setting is off, the trip was created or moved after that
    time, or the date is at the very edge of the calendar.
    """
    if settings.trip_sheet_hour is None:
        return None
    try:
        day = trip.starts_at.astimezone(trip.date_zone(settings.zone)).date() - timedelta(days=1)
        due = datetime(day.year, day.month, day.day, settings.trip_sheet_hour, tzinfo=settings.zone)
        due = due.astimezone(trip.starts_at.tzinfo)
    except OverflowError:
        return None
    if trip.time_set_at is not None and trip.time_set_at > due:
        return None
    return due


def sheet_fields(record: ClubRecord, trip: Trip, settings: ClubSettings, reader: Member | None = None) -> dict:
    """The sheet as the trip stands now. Times are the club's, whoever reads it, unless the trip has a time zone of its own.

    Given a `reader` who is not an organiser (the trip's leader), names are as members see them
    (the reader's own in full) and no rooms are shown while the trip's rooms are held.
    """
    limited = reader is not None and not reader.organiser
    lines = []
    for booking in trip.going:
        member = record.member(booking.member_id)
        name = (member.name_seen_by(reader) if limited else member.shown_name) if member else "Former member"
        guest = f" + {booking.guest_name}" if booking.guest_name else ""
        room = (trip.hut.assigned.get(booking.member_id) if trip.hut and not (limited and trip.rooms_held) else None) or "no room"
        if not booking.bed:
            room = "no bed needed"
        lines.append(_one_line(f"{name}{guest}, {room}"))
    people = eaters_going(record, trip)
    allergies = {_one_line(word) for person in people for word in person.allergies} - {""}
    counts = sorted(diet_counts(people).items())
    return {
        "trip_title": _one_line(trip.title),
        "trip_time": (f"{club_time_text(trip.starts_at, trip.date_zone(settings.zone))} ({trip.timezone})"
                      if trip.timezone else club_time_text(trip.starts_at, settings.zone)),
        "meeting_point": trip.meeting_point,
        "people": "".join(f"{line}\n" for line in lines),
        "diets": ", ".join(f"{diet} {count}" for diet, count in counts) or f"{Diet().diet} 0",
        "allergies": ", ".join(sorted(allergies)) or "none",
        "kit_line": kit_sheet_line(trip),
        "duty_lines": duty_sheet_lines(trip, lambda member_id: _name_of(record, member_id, reader, limited)),
    }


def _name_of(record: ClubRecord, member_id: int, reader: Member | None, limited: bool) -> str:
    member = record.member(member_id)
    if member is None:
        return "Former member"
    return member.name_seen_by(reader) if limited else member.shown_name


def _one_line(text: str) -> str:
    return " ".join(text.split())

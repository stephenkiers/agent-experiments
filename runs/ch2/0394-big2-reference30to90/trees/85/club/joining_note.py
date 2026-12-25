"""The joining note: one mail with everything a person going needs to know, a few days before.

`joining_note_days` before the trip's day, at `reminder_hour`:00, both where the member is. The
text is worked out whenever it is asked for, so the mail and `GET /trips/{id}/note` agree.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Callable

from .duties import duties_note_line
from .records import ClubRecord, Member, Trip
from .privacy import without_contacts
from .settings import ClubSettings
from .clock import member_zone


def joining_note_time(trip: Trip, record: ClubRecord, settings: ClubSettings, member_id: int) -> datetime | None:
    """When this member's note falls due; None if the setting is off or the date is at the calendar's edge."""
    if settings.joining_note_days is None:
        return None
    member = record.member(member_id)
    zone = member_zone(member.timezone if member else None, settings.zone)
    try:
        day = trip.starts_at.astimezone(trip.date_zone(zone)).date() - timedelta(days=settings.joining_note_days)
        local = datetime(day.year, day.month, day.day, settings.reminder_hour, tzinfo=zone)
        return local.astimezone(trip.starts_at.tzinfo)
    except (OverflowError, ValueError):
        return None


def _one_line(text: str) -> str:
    return " ".join(text.split())


def note_fields(record: ClubRecord, trip: Trip, reader: Member, time_text: Callable[[datetime], str]) -> dict:
    """The lines of the note for one reader, each already written out (and free of others' contact details)."""

    def seen(member_id: int | None) -> str:
        member = record.member(member_id)
        return member.name_seen_by(reader) if member else "Former member"

    booking = trip.booking_of(reader.id)
    room, mates = None, []
    if booking is not None and not booking.bed:
        room_text = "no bed needed"
    else:
        hut = trip.hut
        if hut is not None and not (trip.rooms_held and not reader.organiser):
            room = hut.assigned.get(reader.id) or None
        if room:
            order = {b.member_id: place for place, b in enumerate(trip.bedded())}
            mates = [m for m in hut.occupants(room, order) if m != reader.id]
        room_text = room or "not known yet"
    typed = {
        "meet": _one_line(trip.meeting_point) or "to be told",
        "leader": seen(trip.leader_id) if trip.leader_id is not None else "none",
        "room": room_text,
        "mates": ", ".join(seen(m) for m in mates),
    }
    lift = ""
    car = trip.car_of_rider(reader.id)
    if any(c.driver_id == reader.id for c in trip.cars):
        lift = "you are driving"
    elif car is not None:
        typed["driver"], typed["origin"] = seen(car.driver_id), _one_line(car.origin)
        lift = None
    plan = record.meal_plans.get(trip.id)
    meals = sorted(plan.meals, key=lambda meal: (meal.date is None, meal.date or "")) if plan else []
    typed["meals"] = ", ".join(_one_line(meal.name) for meal in meals if reader.id not in meal.skipped) or "none"
    typed = {key: _one_line(value) for key, value in typed.items()}
    typed = without_contacts(typed, record.members.values(), reader.email)
    if lift is None:
        lift = f"{typed['driver']} from {typed['origin']} at {time_text(car.leaves_at)}"
    return {
        "when": time_text(trip.starts_at),
        "meet": typed["meet"],
        "leader": typed["leader"],
        "room": typed["room"],
        "sharing_line": f"Sharing with: {typed['mates']}\n" if mates else "",
        "lift_line": f"Lift: {lift}\n" if lift else "",
        "meals": typed["meals"],
        "duties_line": duties_note_line(trip, reader.id),
    }

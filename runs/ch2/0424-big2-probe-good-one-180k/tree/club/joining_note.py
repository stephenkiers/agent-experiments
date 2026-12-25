"""The joining note: one mail with the six things people ask before a trip."""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import duties, notices as tell
from .clock import club_time_text, member_zone, trip_date, trip_time_text
from .notices import Notice
from .places import TripPlaces
from .records import ClubRecord, Member, Trip
from .settings import ClubSettings


def name_for(viewer: Member, member: Member) -> str:
    """As in views: full for organisers and oneself, otherwise short (kept here to avoid an import loop)."""
    return member.name if viewer.organiser or viewer.id == member.id else member.short_name


def note_time(trip: Trip, places: TripPlaces, member: Member | None) -> datetime | None:
    """`joining_note_days` before the trip's day, at `reminder_hour`:00 where the member is."""
    days = places.settings.joining_note_days
    if days is None:
        return None
    zone = member_zone(member, places.settings.zone)
    day = trip_date(trip, member, places.settings.zone) - timedelta(days=days)
    return datetime(day.year, day.month, day.day, places.settings.reminder_hour, tzinfo=zone)


def text(record: ClubRecord, trip: Trip, member: Member, settings: ClubSettings) -> str:
    zone, label = settings.zone, ""
    if member.timezone:
        zone, label = ZoneInfo(member.timezone), f" ({member.timezone})"
    booking = trip.booking_of(member.id)
    leader = record.member(trip.leader_id) if trip.leader_id is not None else None
    when, label = trip_time_text(trip, trip.starts_at, zone, label)
    lines = [f"When: {when}{label}",
             f"Meet: {trip.meeting_point or 'to be told'}",
             f"Leader: {name_for(member, leader) if leader else 'none'}"]
    hut = trip.hut
    room = None if hut is None or hut.held else hut.assigned.get(member.id)
    if booking is not None and not booking.bed:
        lines.append("Room: no bed needed")
    elif room is None:
        lines.append("Room: not known yet")
    else:
        lines.append(f"Room: {room}")
        order = {b.member_id: at for at, b in enumerate(trip.going)}
        others = [record.member(m) for m in hut.occupants(room, order) if m != member.id and record.member(m)]
        if others:
            lines.append("Sharing with: " + ", ".join(name_for(member, other) for other in others))
    for car in trip.cars:
        if car.driver_id == member.id:
            lines.append("Lift: you are driving")
        elif car.rider(member.id):
            driver = record.member(car.driver_id)
            lines.append(f"Lift: {name_for(member, driver) if driver else 'Former member'} from "
                         f"{car.leaves_from} at {''.join(trip_time_text(trip, car.leaves_at, zone, label))}")
    plan = record.meal_plans.get(trip.id)
    eating = [meal.name for meal in plan.meals if member.id not in meal.skipped] if plan else []
    lines.append("Meals: " + (", ".join(eating) or "none"))
    duty_line = duties.note_line(trip, member.id)
    if duty_line:
        lines.append(duty_line)
    return "\n".join(lines)


def send_joining_notes(trip: Trip, places: TripPlaces) -> None:
    """Each person going gets the note once, when their time comes; a late arrival gets it at once."""
    if places.settings.joining_note_days is None:
        return
    for booking in trip.going:
        member_id = booking.member_id
        if member_id in trip.note_sent:
            continue
        member = places.record.member(member_id)
        if member is None or places.now < note_time(trip, places, member):
            continue
        trip.note_sent.append(member_id)
        places.notices.append(Notice(tell.JOINING_NOTE, member_id, trip.id))

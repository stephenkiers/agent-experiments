"""What each caller is shown. Phone numbers and full names are for organisers only.

Every function runs in the caller's transaction and may raise sqlite3.Error.
"""

from __future__ import annotations

from typing import List

from . import bookings, clock, lookups
from .context import Work
from .models import Attendee, Json, Member, Status, Trip


def member(record: Member) -> Json:
    """For organisers."""
    return {"id": record.id, "name": record.name, "email": record.email,
            "phone": record.phone, "organiser": record.organiser}


def member_page(work: Work, limit: int, offset: int) -> Json:
    """Current members by name. `next_offset` is None on the last page."""
    found = [member(record) for record in work.store.active_members(limit, offset)]
    return {"members": found, "next_offset": offset + limit if len(found) == limit else None}


def trip_summary(work: Work, trip: Trip) -> Json:
    """What anyone logged in may know about a trip. Runs in the caller's transaction. Raises sqlite3.Error."""
    return {
        "id": trip.id,
        "title": trip.title,
        "description": trip.description,
        "starts_at": clock.iso(trip.starts_at),
        "starts_at_local": clock.local_short(trip.starts_at, work.config.zone),
        "places": trip.places,
        "places_taken": bookings.places_taken(work.store, trip.id),
        "cancelled": trip.cancelled,
        "contacts": [contact.id for contact in work.store.contacts(trip.id)],
    }


def trip_page(work: Work, *, include_past: bool, limit: int, offset: int) -> Json:
    """Upcoming trips, soonest first; cancelled ones included and marked."""
    after = None if include_past else work.now
    found = [trip_summary(work, trip) for trip in work.store.trips(after, limit, offset)]
    return {"trips": found, "next_offset": offset + limit if len(found) == limit else None}


def short_name(name: str) -> str:
    """'Mary O'Brien' -> 'Mary O.'"""
    parts = name.split()
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else name


def trip_detail(work: Work, viewer: Member, trip_id: int) -> Json:
    """One trip as `viewer` may see it. Raises Refused 404."""
    trip = lookups.trip(work.store, trip_id)
    result = trip_summary(work, trip)
    mine = work.store.booking(trip_id, viewer.id)
    result["your_status"] = mine.status.value if mine else None
    if mine:
        result["your_guest_name"] = mine.guest_name
        if mine.status is Status.WAITING:
            result["your_position"] = bookings.position(work.store, mine)

    going = work.store.attendees(trip_id, Status.GOING)
    if viewer.organiser:
        result["going"] = _full_list(going)
        result["waiting"] = _full_list(bookings.waiting(work.store, trip_id))
    elif mine and mine.status is Status.GOING:
        result["going"] = [
            {"name": short_name(a.member.name), "guest": bool(a.booking.guest_name)}
            for a in going if a.member.id != viewer.id
        ]
    return result


def _full_list(attendees: List[Attendee]) -> List[Json]:
    entries = []
    for a in attendees:
        entry: Json = {"member_id": a.member.id, "name": a.member.name, "phone": a.member.phone}
        if a.booking.guest_name:
            entry["guest_name"] = a.booking.guest_name
        entries.append(entry)
    return entries

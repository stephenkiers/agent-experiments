"""Creating, changing, cancelling and showing trips.

Every function here must be called inside a transaction (`conn`). Besides the
Refused errors listed, each can raise ClockError, OSError and sqlite3.Error.
Callers have already checked that organiser-only actions come from an organiser.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Dict, List

from . import bookings, fields
from . import clock as timeutil
from .context import Club, get_member, get_trip
from .errors import Refused
from .models import BookingStatus, Json, LogAction, MailKind, Member, Page, Trip, TripChanges
from .store import bookings as booking_store
from .store import trips as store


def create(club: Club, conn: sqlite3.Connection, actor: Member, body: Json) -> int:
    """Returns the new trip's id. Raises Refused: 400 bad fields, 404 unknown contact."""
    title = fields.title(body)
    description = fields.description(body)
    starts_at = _require_future(club, fields.starts_at(body))
    contacts = fields.contacts(body) if "contacts" in body else [actor.id]
    trip_id = store.insert(conn, title, description, starts_at, fields.places(body))
    _set_contacts(conn, trip_id, contacts)
    club.record(conn, actor, LogAction.TRIP_CREATED, trip_id, details={"title": title})
    return trip_id


def update(club: Club, conn: sqlite3.Connection, actor: Member, trip_id: int, body: Json) -> None:
    """Change the supplied fields, tell people, and hand out any new places.

    Raises Refused: 404 no such trip or contact; 400 bad fields or a time in the
    past; 409 cancelled, or changing time or places after the start.
    """
    trip = get_trip(conn, trip_id)
    if trip.cancelled:
        raise Refused(409, "This trip has been cancelled and cannot be changed.")
    # Sending back the existing time is not a change (screens often send every field).
    if body.get("starts_at") == timeutil.iso(trip.starts_at):
        body = {k: v for k, v in body.items() if k != "starts_at"}
    wanted = fields.trip_changes(body)
    changed = _collect_changes(club, trip, wanted)
    started = not bookings.is_open(club, trip)
    if started and ("places" in changed or "starts_at" in changed):
        raise Refused(409, "This trip has started; its time and places cannot be changed.")
    _apply_changes(club, conn, actor, trip, changed, wanted)
    if not started:
        after = get_trip(conn, trip_id)
        _notify_changes(club, conn, trip, after, changed)
        bookings.hand_out_free_places(club, conn, trip_id, freed=after.places > trip.places)


def cancel(club: Club, conn: sqlite3.Connection, actor: Member, trip_id: int, body: Json) -> None:
    """Cancel and tell everyone going or waiting.

    Raises Refused: 404 no such trip; 400 bad reason; 409 already cancelled or started.
    """
    trip = get_trip(conn, trip_id)
    reason = fields.reason(body)
    bookings.require_open(club, trip)
    store.update(conn, trip_id, {"cancelled": True})
    club.record(conn, actor, LogAction.TRIP_CANCELLED, trip_id, details={"reason": reason})
    for entry in booking_store.going_or_waiting(conn, trip_id):
        club.trip_mail(conn, MailKind.CANCELLED, entry.member, trip,
                       reason=f"Reason: {reason}" if reason else "")


def view(club: Club, conn: sqlite3.Connection, viewer: Member, trip: Trip,
         detail: bool = False) -> Json:
    """A trip as `viewer` is allowed to see it; `detail` adds who is on it."""
    result = _summary(club, conn, viewer, trip)
    if viewer.organiser:
        result.update(_organiser_summary(conn, trip.id))
        if detail:
            result.update(_organiser_detail(conn, trip.id))
    elif detail:
        result.update(_member_detail(conn, viewer, trip.id))
    return result


def list_page(club: Club, conn: sqlite3.Connection, viewer: Member, include_past: bool,
              which: Page) -> List[Json]:
    """One page of trips, soonest first."""
    return [view(club, conn, viewer, trip)
            for trip in store.page(conn, club.now(), include_past, which)]


def _require_future(club: Club, starts_at: datetime) -> datetime:
    if starts_at <= club.now():
        raise Refused(400, "A trip must start in the future.")
    return starts_at


def _set_contacts(conn: sqlite3.Connection, trip_id: int, member_ids: List[int]) -> None:
    for member_id in member_ids:
        if not get_member(conn, member_id).organiser:
            raise Refused(400, "Only organisers can be contacts for a trip.")
    store.set_contacts(conn, trip_id, member_ids)


def _collect_changes(club: Club, trip: Trip, wanted: TripChanges) -> Dict[str, object]:
    """Column values that really differ from the trip now."""
    changed: Dict[str, object] = {}
    if wanted.title is not None and wanted.title != trip.title:
        changed["title"] = wanted.title
    if wanted.description is not None and wanted.description != trip.description:
        changed["description"] = wanted.description
    if wanted.places is not None and wanted.places != trip.places:
        changed["places"] = wanted.places
    if wanted.starts_at is not None:
        starts_at = _require_future(club, wanted.starts_at)
        if timeutil.iso(starts_at) != timeutil.iso(trip.starts_at):
            changed["starts_at"] = timeutil.iso(starts_at)
    return changed


def _apply_changes(club: Club, conn: sqlite3.Connection, actor: Member, trip: Trip,
                   changed: Dict[str, object], wanted: TripChanges) -> None:
    before: Json = {"title": trip.title, "description": trip.description, "places": trip.places,
                    "starts_at": timeutil.iso(trip.starts_at)}
    store.update(conn, trip.id, changed)
    details: Json = {key: [before[key], value] for key, value in changed.items()}
    if wanted.contacts is not None:
        old_contacts = [c.id for c in store.contacts(conn, trip.id)]
        _set_contacts(conn, trip.id, wanted.contacts)
        details["contacts"] = [old_contacts, wanted.contacts]
    if details:
        club.record(conn, actor, LogAction.TRIP_CHANGED, trip.id, details=details)


def _notify_changes(club: Club, conn: sqlite3.Connection, before: Trip, after: Trip,
                    changed: Dict[str, object]) -> None:
    """Email those going or waiting about a new time, title or description."""
    news = []
    if "starts_at" in changed:
        news.append(f"New time: {club.when(after.starts_at)} (was {club.when(before.starts_at)}).")
    if "title" in changed:
        news.append(f"New title: {after.title} (was {before.title}).")
    if "description" in changed:
        news.append(f"New details:\n{after.description or '(none)'}")
    if not news:
        return
    for entry in booking_store.going_or_waiting(conn, after.id):
        club.trip_mail(conn, MailKind.CHANGED, entry.member, after, news="\n".join(news))


def _summary(club: Club, conn: sqlite3.Connection, viewer: Member, trip: Trip) -> Json:
    return {
        "id": trip.id, "title": trip.title, "description": trip.description,
        "starts_at": timeutil.iso(trip.starts_at), "starts_at_local": club.when(trip.starts_at),
        "places": trip.places, "places_taken": booking_store.places_taken(conn, trip.id),
        "cancelled": trip.cancelled,
        "your_booking": bookings.booking_summary(conn, trip.id, viewer.id),
    }


def _organiser_summary(conn: sqlite3.Connection, trip_id: int) -> Json:
    waiting = booking_store.entries_with_status(conn, trip_id, BookingStatus.WAITING)
    return {"contacts": [c.id for c in store.contacts(conn, trip_id)],
            "waiting_count": len(waiting)}


def _organiser_detail(conn: sqlite3.Connection, trip_id: int) -> Json:
    """Full names and phone numbers: organisers only."""
    result: Json = {}
    for status in (BookingStatus.GOING, BookingStatus.WAITING):
        people: List[Json] = []
        for entry in booking_store.entries_with_status(conn, trip_id, status):
            person: Json = {"member_id": entry.member.id, "name": entry.member.name,
                            "phone": entry.member.phone}
            if entry.booking.guests:
                person["guest_name"] = ", ".join(entry.booking.guests)
            people.append(person)
        result[status.value] = people
    return result


def _member_detail(conn: sqlite3.Connection, viewer: Member, trip_id: int) -> Json:
    """Members with a place see the others' short names, and never a guest's name."""
    booking = booking_store.live(conn, trip_id, viewer.id)
    if booking is None or booking.status != BookingStatus.GOING:
        return {}
    return {"going": [
        _short_name(entry.member.name) + (" + guest" if entry.booking.guests else "")
        for entry in booking_store.entries_with_status(conn, trip_id, BookingStatus.GOING)
        if entry.member.id != viewer.id and not entry.member.unlisted
    ]}


def _short_name(name: str) -> str:
    words = name.split()
    return f"{words[0]} {words[-1][0].upper()}." if len(words) > 1 else name

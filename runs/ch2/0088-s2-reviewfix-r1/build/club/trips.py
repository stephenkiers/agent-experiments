"""Creating, changing, cancelling, reopening and showing trips.

Callers must have checked that `actor` is a logged-in organiser for anything that
changes a trip. Every function raises sqlite3.Error if the database fails, which
undoes the whole transaction. None of them reads or writes files; email is only
queued, so mail problems cannot fail them.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from . import bookings, clock, fields, limits, notices, reminders
from .context import Work
from .errors import Refused
from .fields import Body
from .models import Action, MailKind, Member, Recipient, Status, Trip

CHANGEABLE = {"title", "starts_at", "places", "contacts"}


def get(work: Work, trip_id: int) -> Trip:
    """Raises Refused(404)."""
    trip = work.db.trip(trip_id)
    if trip is None:
        raise Refused(404, "There is no such trip.")
    return trip


def create(work: Work, actor: Member, body: Body) -> int:
    """Add a trip from {title, starts_at, places[, contacts]} and return its id.

    Raises Refused(400) if a field is missing or wrong, including a start that is
    not in the future or a contact who is not an organiser.
    """
    title = fields.text(body, "title", limits.TITLE_MAX)
    starts_at = fields.future_time(body, "starts_at", work.now)
    places = fields.places(body)
    contacts = _contacts(work, body) if "contacts" in body else [actor.id]
    trip_id = work.db.insert_trip(title, starts_at, places)
    work.db.set_contacts(trip_id, contacts)
    work.log(actor, Action.TRIP_CREATE, trip_id, detail={
        "title": title, "starts_at": clock.iso(starts_at), "places": places})
    return trip_id


# --- changing a trip ------------------------------------------------------------

@dataclass(frozen=True)
class Changes:
    """What a PATCH really alters; None means unchanged."""

    title: str | None
    starts_at: int | None
    places: int | None
    contacts: list[int] | None


def update(work: Work, actor: Member, trip_id: int, body: Body) -> None:
    """Change any of title, starts_at, places, contacts.

    Members going or waiting are emailed about a new title or time, and places
    that come free are handed out. After the start only title and contacts can
    change, and nobody is emailed.

    Raises Refused: 404 no such trip; 409 cancelled, or a time or places change
    after the start; 400 nothing to change or a wrong value.
    """
    before = get(work, trip_id)
    changes = _parse_changes(work, before, body)
    free_before = bookings.free_places(work, before)
    after = _apply_changes(work, actor, before, changes)
    if after.starts_at > work.now:
        _notify_and_settle(work, before, after, free_before)


def _parse_changes(work: Work, trip: Trip, body: Body) -> Changes:
    if trip.cancelled:
        raise Refused(409, "This trip has been cancelled.")
    if not body or set(body) - CHANGEABLE:
        raise Refused(400, "You can change: title, starts_at, places, contacts.")
    if trip.starts_at <= work.now and {"starts_at", "places"} & set(body):
        raise Refused(409, "This trip has started, so its time and places cannot change.")
    title = fields.text(body, "title", limits.TITLE_MAX) if "title" in body else None
    starts_at = (fields.future_time(body, "starts_at", work.now)
                 if "starts_at" in body else None)
    places = fields.places(body) if "places" in body else None
    return Changes(
        title=None if title == trip.title else title,
        starts_at=None if starts_at == trip.starts_at else starts_at,
        places=None if places == trip.places else places,
        contacts=_contacts(work, body) if "contacts" in body else None,
    )


def _apply_changes(work: Work, actor: Member, trip: Trip, changes: Changes) -> Trip:
    detail: dict[str, Any] = {}
    if changes.title is not None:
        work.db.set_trip_title(trip.id, changes.title)
        detail["title"] = {"from": trip.title, "to": changes.title}
    if changes.starts_at is not None:
        work.db.set_trip_start(trip.id, changes.starts_at)
        detail["starts_at"] = {"from": clock.iso(trip.starts_at),
                               "to": clock.iso(changes.starts_at)}
    if changes.places is not None:
        work.db.set_trip_places(trip.id, changes.places)
        detail["places"] = {"from": trip.places, "to": changes.places}
    if changes.contacts is not None:
        work.db.set_contacts(trip.id, changes.contacts)
        detail["contacts"] = changes.contacts
    work.log(actor, Action.TRIP_UPDATE, trip.id, detail=detail)
    return get(work, trip.id)


def _notify_and_settle(work: Work, before: Trip, after: Trip, free_before: int) -> None:
    moved = after.starts_at != before.starts_at
    if moved:
        notices.withdraw(work, before, {MailKind.REMINDER})
    if moved or after.title != before.title:
        _tell_of_change(work, before, after)
    if moved or after.places != before.places:
        bookings.settle(work, after, free_before, "places were added")
    reminders.send_due(work, after)


def _tell_of_change(work: Work, before: Trip, after: Trip) -> None:
    # A change notice not yet sent is replaced, keeping what the member last knew.
    unheard = {mail.member_id: mail.values for mail in work.db.unsent_trip_mail(after.id)
               if mail.kind is MailKind.TRIP_CHANGED}
    notices.withdraw(work, after, {MailKind.TRIP_CHANGED})
    notices.rewrite(work, after, {"title": after.title, "when": work.when(after.starts_at)})
    for member in _people(work, after.id):
        old = unheard.get(member.id, {"old_title": before.title,
                                      "old_when": work.when(before.starts_at)})
        notices.send(work, MailKind.TRIP_CHANGED, Recipient.of(member),
                     {"old_title": old["old_title"], "old_when": old["old_when"]}, after)


# --- calling off and reopening --------------------------------------------------

def cancel(work: Work, actor: Member, trip_id: int, body: Body) -> None:
    """Call a trip off and email everyone going or waiting. Takes {[reason]}.

    Raises Refused: 404 no such trip; 409 already cancelled or started;
    400 bad reason.
    """
    trip = get(work, trip_id)
    if trip.cancelled:
        raise Refused(409, "This trip is already cancelled.")
    if trip.starts_at <= work.now:
        raise Refused(409, "This trip has already started.")
    reason = fields.text(body, "reason", limits.REASON_MAX, required=False)
    work.db.set_trip_cancelled(trip.id, True)
    notices.withdraw(work, trip, notices.BOOKING_NEWS | {MailKind.ORGANISER_ALERT})
    for member in _people(work, trip.id):
        notices.send(work, MailKind.CANCELLED, Recipient.of(member), {"reason": reason}, trip)
    work.log(actor, Action.TRIP_CANCEL, trip.id, detail={"reason": reason})


def reopen(work: Work, actor: Member, trip_id: int) -> None:
    """Undo a cancellation. Bookings and queue order are as they were.

    Raises Refused: 404 no such trip; 409 not cancelled, or already started.
    """
    trip = get(work, trip_id)
    if not trip.cancelled:
        raise Refused(409, "This trip has not been cancelled.")
    if trip.starts_at <= work.now:
        raise Refused(409, "This trip has already started.")
    work.db.set_trip_cancelled(trip.id, False)
    reopened = get(work, trip.id)
    notices.withdraw(work, reopened, {MailKind.CANCELLED})
    for member in _people(work, trip.id):
        notices.send(work, MailKind.REOPENED, Recipient.of(member), trip=reopened)
    work.log(actor, Action.TRIP_REOPEN, trip.id)
    bookings.settle(work, reopened, 0, "the trip was reopened")
    reminders.send_due(work, reopened)


# --- showing trips --------------------------------------------------------------

def listing(work: Work, viewer: Member, include_past: bool = False) -> list[dict[str, Any]]:
    return [summary(work, viewer, trip) for trip in work.db.trips(work.now, include_past)]


def summary(work: Work, viewer: Member, trip: Trip) -> dict[str, Any]:
    result: dict[str, Any] = {
        "id": trip.id, "title": trip.title, "starts_at": clock.iso(trip.starts_at),
        "starts_at_local": work.when(trip.starts_at), "places": trip.places,
        "places_taken": bookings.places_taken(work, trip.id),
        "cancelled": trip.cancelled,
        "my_booking": bookings.status(work, trip.id, viewer.id),
    }
    if viewer.organiser:
        result["contacts"] = [member.id for member in work.db.contacts(trip.id)]
    return result


def detail(work: Work, viewer: Member, trip_id: int) -> dict[str, Any]:
    """Organisers see everyone. A member with a place sees the others by short name.

    Raises Refused(404).
    """
    trip = get(work, trip_id)
    result = summary(work, viewer, trip)
    if viewer.organiser:
        for status in Status:
            result[status.value] = []
            for booking in work.db.bookings(trip.id, status):
                member = work.db.member(booking.member_id)
                assert member is not None
                result[status.value].append({
                    "member_id": member.id, "name": member.name, "phone": member.phone,
                    "guest_name": bookings.guest_label(booking.guests) or None})
    elif result["my_booking"] and result["my_booking"]["status"] == Status.GOING.value:
        result["going"] = []
        for booking in work.db.bookings(trip.id, Status.GOING):
            member = work.db.member(booking.member_id)
            assert member is not None
            if member.id != viewer.id:
                result["going"].append({"name": short_name(member.name),
                                        "guests": len(booking.guests)})
    return result


def short_name(name: str) -> str:
    """'Mary Olsen' -> 'Mary O.'"""
    parts = name.split()
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else name


def _people(work: Work, trip_id: int) -> list[Member]:
    """The members going, then those waiting."""
    members = (work.db.member(booking.member_id) for status in Status
               for booking in work.db.bookings(trip_id, status))
    return [member for member in members if member is not None and member.active]


def _contacts(work: Work, body: Body) -> list[int]:
    value = body["contacts"]
    if not isinstance(value, list) or not all(
            type(item) is int and 0 < item < limits.ID_MAX for item in value):
        raise Refused(400, "'contacts' must be a list of organiser ids.")
    for member_id in value:
        member = work.db.member(member_id)
        if member is None or not member.active or not member.organiser:
            raise Refused(400, f"Member {member_id} is not an organiser.")
    return sorted(set(value))

"""Creating, changing and cancelling trips.

Every function runs in the caller's transaction and may raise sqlite3.Error, plus
the Refused statuses given. Callers check that `actor` is an organiser.
"""

from __future__ import annotations

from dataclasses import fields, replace
from typing import List, Set

from . import bookings, clock, history, lookups, mail, notify
from .context import Work
from .errors import bad_request, conflict
from .models import Action, MailKind, Member, Recipient, Trip
from .requests import CancelRequest, NewTrip, TripChanges


def create(work: Work, actor: Member, new: NewTrip) -> int:
    """Returns the id. Raises Refused 400 (past start, or a contact isn't an organiser)."""
    _check_future(work, new.starts_at)
    trip_id = work.store.insert_trip(new.title, new.description, new.starts_at, new.places)
    _set_contacts(work, trip_id, [actor.id] if new.contacts is None else new.contacts)
    history.record(work, actor, Action.CREATED_TRIP, trip_id)
    return trip_id


def _check_future(work: Work, starts_at: int) -> None:
    if starts_at <= work.now:
        raise bad_request("A trip must start in the future.")


def _set_contacts(work: Work, trip_id: int, ids: List[int]) -> None:
    for member_id in ids:
        member = work.store.member(member_id)
        if member is None or not (member.active and member.organiser):
            raise bad_request("contacts must be a list of organiser ids.")
    work.store.set_contacts(trip_id, ids)


def update(work: Work, actor: Member, trip_id: int, changes: TripChanges) -> None:
    """Change a trip, tell people what matters to them and pass on any new places.

    Raises Refused 400 (past start, bad contacts), 404, or 409 (cancelled, or started
    and the time or places would change).
    """
    old = lookups.trip(work.store, trip_id)
    new = _apply(old, changes)
    changed = {field.name for field in fields(Trip) if getattr(old, field.name) != getattr(new, field.name)}
    _check_allowed(work, old, new, changed)

    free_before = bookings.free_places(work.store, old)
    work.store.save_trip(new)
    if changes.contacts is not None:
        _set_contacts(work, trip_id, changes.contacts)

    described = _describe(work, old, new, changed, contacts_sent=changes.contacts is not None)
    if described:
        history.record(work, actor, Action.CHANGED_TRIP, trip_id, details=described)
    if work.now < new.starts_at and changed & {"title", "starts_at"}:
        _tell_changed(work, old, new)
    bookings.rebalance(work, new, free_before)


def _apply(trip: Trip, changes: TripChanges) -> Trip:
    return replace(
        trip,
        title=trip.title if changes.title is None else changes.title,
        description=trip.description if changes.description is None else changes.description,
        starts_at=trip.starts_at if changes.starts_at is None else changes.starts_at,
        places=trip.places if changes.places is None else changes.places,
    )


def _check_allowed(work: Work, old: Trip, new: Trip, changed: Set[str]) -> None:
    if old.cancelled and changed:
        raise conflict("A cancelled trip can't be changed.")
    if work.now >= old.starts_at and changed & {"starts_at", "places"}:
        raise conflict("This trip has already started, so its time and places can't change.")
    if "starts_at" in changed:
        _check_future(work, new.starts_at)


def _describe(work: Work, old: Trip, new: Trip, changed: Set[str], *, contacts_sent: bool) -> str:
    """The change in words, for the history."""
    zone = work.config.zone
    parts = []
    if "title" in changed:
        parts.append(f"title: {old.title} -> {new.title}")
    if "description" in changed:
        parts.append("description: (text) -> (text)")
    if "places" in changed:
        parts.append(f"places: {old.places} -> {new.places}")
    if "starts_at" in changed:
        was, now = clock.local_short(old.starts_at, zone), clock.local_short(new.starts_at, zone)
        parts.append(f"starts_at: {was} -> {now}")
    if contacts_sent:
        parts.append(f"contacts: {[member.id for member in work.store.contacts(new.id)]}")
    return "; ".join(parts)


def _tell_changed(work: Work, old: Trip, new: Trip) -> None:
    zone = work.config.zone
    lines = []
    if old.title != new.title:
        lines.append(f"It was called \"{old.title}\" and is now \"{new.title}\".")
    if old.starts_at != new.starts_at:
        mail.withdraw(work.store, trip_id=new.id, kind=MailKind.REMINDER)
        lines.append(f"It was due to start on {clock.local_long(old.starts_at, zone)} "
                     f"and now starts on {clock.local_long(new.starts_at, zone)}.")
    for recipient in _everyone(work, new.id):
        notify.tell(work, MailKind.TRIP_CHANGED, recipient, new, {"changes": "\n".join(lines)})


def _everyone(work: Work, trip_id: int) -> List[Recipient]:
    """Current members going or waiting."""
    return [Recipient.of(a.member) for a in work.store.attendees(trip_id) if a.member.active]


def cancel(work: Work, actor: Member, trip_id: int, request: CancelRequest) -> None:
    """Raises Refused 404, or 409 (already cancelled or started)."""
    trip = lookups.trip(work.store, trip_id)
    bookings.check_open(work, trip)
    work.store.save_trip(replace(trip, cancelled=True))
    history.record(work, actor, Action.CANCELLED_TRIP, trip_id, details=request.reason)
    mail.withdraw(work.store, trip_id=trip_id)  # anything unsent is now out of date
    reason_line = f"Reason: {request.reason}\n" if request.reason else ""
    for recipient in _everyone(work, trip_id):
        notify.tell(work, MailKind.TRIP_CANCELLED, recipient, trip, {"reason_line": reason_line})

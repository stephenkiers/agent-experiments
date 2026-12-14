"""Organising trips: create, change and cancel."""
from dataclasses import replace
from typing import Dict, Optional, Tuple

from .bookings import fill_free_places, free_places, require_open_trip, require_trip
from .clock import to_iso
from .errors import Conflict, Invalid
from .models import LogAction, MailKind, Trip
from .notify import email_everyone_on_trip
from .parsing import Cancellation, NewTrip, TripChanges
from .reminders import start_reminders_again
from .unit import Unit

Differences = Dict[str, object]


def create_trip(unit: Unit, new: NewTrip) -> int:
    """Return the new trip's id; its creator is its contact. Raises Invalid."""
    assert unit.actor is not None
    if new.starts_at <= unit.now:
        raise Invalid("A trip must start in the future.")
    trip_id = unit.repo.add_trip(new.title, new.starts_at, new.places)
    unit.repo.set_contacts(trip_id, (unit.actor.id,))
    unit.record(LogAction.TRIP_CREATED, trip_id, detail={
        "title": new.title, "starts_at": to_iso(new.starts_at), "places": new.places})
    return trip_id


def change_trip(unit: Unit, trip_id: int, changes: TripChanges) -> None:
    """Raises NotFound, Invalid or Conflict."""
    trip = require_trip(unit, trip_id)
    updated = _with_changes(trip, changes)
    _check_change_allowed(unit, trip, updated)
    differences = _differences(trip, updated)
    contacts = _replace_contacts(unit, trip_id, changes.contacts)
    if contacts:
        differences["contacts"] = contacts
    free_before = free_places(unit, trip)
    if updated != trip:
        _save_and_notify(unit, trip, updated)
        fill_free_places(unit, trip_id, free_before)
    if differences:
        unit.record(LogAction.TRIP_CHANGED, trip_id, detail=differences)


def _with_changes(trip: Trip, changes: TripChanges) -> Trip:
    return replace(
        trip, title=trip.title if changes.title is None else changes.title,
        starts_at=trip.starts_at if changes.starts_at is None else changes.starts_at,
        places=trip.places if changes.places is None else changes.places)


def _check_change_allowed(unit: Unit, old: Trip, new: Trip) -> None:
    if old == new:
        return
    if old.cancelled:
        raise Conflict("A cancelled trip cannot be changed.")
    moved = new.starts_at != old.starts_at
    if unit.now >= old.starts_at and (moved or new.places != old.places):
        raise Conflict("This trip has already started.")
    if moved and new.starts_at <= unit.now:
        raise Invalid("A trip must start in the future.")


def _differences(old: Trip, new: Trip) -> Differences:
    before = {"title": old.title, "starts_at": to_iso(old.starts_at), "places": old.places}
    after = {"title": new.title, "starts_at": to_iso(new.starts_at), "places": new.places}
    return {k: {"from": before[k], "to": after[k]} for k in before if before[k] != after[k]}


def _replace_contacts(unit: Unit, trip_id: int,
                      wanted: Optional[Tuple[int, ...]]) -> Optional[Differences]:
    """Set the contacts if asked to; return what changed. Raises Invalid."""
    if wanted is None:
        return None
    for member_id in wanted:
        member = unit.repo.active_member(member_id)
        if member is None or not member.organiser:
            raise Invalid(f"Member {member_id} is not an organiser.")
    old = tuple(c.id for c in unit.repo.contacts(trip_id))
    if old == wanted:
        return None
    unit.repo.set_contacts(trip_id, wanted)
    return {"from": list(old), "to": list(wanted)}


def _save_and_notify(unit: Unit, old: Trip, new: Trip) -> None:
    """Save, and email those on the trip about a new title or time."""
    unit.repo.save_trip(new)
    if new.starts_at != old.starts_at:
        start_reminders_again(unit, new.id)
    if unit.now < new.starts_at and (new.title, new.starts_at) != (old.title, old.starts_at):
        email_everyone_on_trip(unit, MailKind.CHANGED, new, old_title=old.title)


def cancel_trip(unit: Unit, trip_id: int, cancellation: Cancellation) -> None:
    """Raises NotFound, or Conflict if already cancelled or started."""
    trip = require_open_trip(unit, trip_id)
    cancelled = replace(trip, cancelled=True)
    unit.repo.save_trip(cancelled)
    reason = cancellation.reason
    unit.record(LogAction.TRIP_CANCELLED, trip_id,
                detail={"reason": reason} if reason else None)
    email_everyone_on_trip(unit, MailKind.CANCELLED, cancelled,
                           reason=f"Reason: {reason}" if reason else "")

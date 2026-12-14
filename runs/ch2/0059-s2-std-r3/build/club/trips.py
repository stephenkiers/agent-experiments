"""Setting up, changing and cancelling trips.

Every function may raise sqlite3.Error from storage, besides the refusals it names.
"""

import hashlib
import json
from dataclasses import dataclass, replace
from datetime import datetime

from club import bookings, messages, rules
from club.action import Action
from club.errors import Refusal, Refused
from club.models import Member, Trip

MAX_UPCOMING_TRIPS = 500
MAX_PAST_TRIPS_LISTED = 500


@dataclass(frozen=True)
class NewTrip:
    title: str
    starts_at: datetime
    places: int


@dataclass(frozen=True)
class TripChange:
    """The fields to change; None leaves a field as it is."""

    title: str | None
    starts_at: datetime | None
    places: int | None
    contacts: tuple[int, ...] | None


def create_trip(action: Action, organiser: Member, new: NewTrip, request_key: str | None) -> int:
    """Set up a trip with its creator as contact.

    With a request_key, repeating the request returns the first trip's id.
    Refused(INVALID) for a start in the past; Refused(CONFLICT) if the key was used for
    a different trip or there are too many upcoming trips.
    """
    fingerprint = hashlib.sha256(
        json.dumps([new.title, new.starts_at.isoformat(), new.places]).encode()
    ).hexdigest()
    if request_key is not None:
        earlier = action.tx.trip_request(organiser.id, request_key)
        if earlier is not None:
            if earlier[0] != fingerprint:
                raise Refused(Refusal.CONFLICT, "this Idempotency-Key was used for another trip")
            return earlier[1]
    _require_future(action, new.starts_at)
    if len(action.tx.upcoming_trips(action.now)) >= MAX_UPCOMING_TRIPS:
        raise Refused(Refusal.CONFLICT, "there are too many upcoming trips")
    trip_id = action.tx.add_trip(new.title, new.starts_at, new.places)
    action.tx.set_contacts(trip_id, (organiser.id,))
    if request_key is not None:
        action.tx.add_trip_request(organiser.id, request_key, fingerprint, trip_id)
    return trip_id


def change_trip(action: Action, trip_id: int, change: TripChange) -> None:
    """Apply an organiser's changes.

    People signed up are emailed about a new title or start. A new start means reminders
    are sent again. Extra places are filled from the waiting list; fewer places never
    removes anyone. Refused(NOT_FOUND) for an unknown trip; Refused(CONFLICT) if it is
    cancelled or started; Refused(INVALID) for a start in the past or a contact who is
    not an organiser.
    """
    before = action.trip(trip_id)
    if before.cancelled or rules.has_started(before, action.now):
        raise Refused(Refusal.CONFLICT, "a cancelled or started trip cannot be changed")
    after = replace(
        before,
        title=before.title if change.title is None else change.title,
        starts_at=before.starts_at if change.starts_at is None else change.starts_at,
        places=before.places if change.places is None else change.places,
    )
    moved = after.starts_at != before.starts_at
    if moved:
        _require_future(action, after.starts_at)
    action.tx.save_trip(after)
    if change.contacts is not None:
        _set_contacts(action, trip_id, change.contacts)
    if moved:
        action.tx.forget_reminders(trip_id)
    if moved or after.title != before.title:
        for member in _signed_up(action, trip_id):
            action.tx.queue_mail(
                messages.trip_changed(member, before, after, action.config.timezone)
            )
    # A later start can take a trip out of the late window, so people can move up again.
    left_late_window = moved and not rules.in_late_window(
        after, action.now, action.config.late_window_hours
    )
    if after.places > before.places or left_late_window:
        bookings.fill_places(action, after)


def cancel_trip(action: Action, trip_id: int) -> None:
    """Cancel a trip and tell everyone signed up or waiting. Repeating it does nothing.

    Refused(NOT_FOUND) for an unknown trip; Refused(CONFLICT) if it has started.
    """
    trip = action.trip(trip_id)
    if trip.cancelled:
        return
    if rules.has_started(trip, action.now):
        raise Refused(Refusal.CONFLICT, "a trip that has started cannot be cancelled")
    action.tx.save_trip(replace(trip, cancelled=True))
    for member in _signed_up(action, trip_id):
        action.tx.queue_mail(messages.trip_cancelled(member, trip, action.config.timezone))


def list_trips(action: Action, include_past: bool) -> list[Trip]:
    """Upcoming trips, cancelled ones included, after any past ones asked for."""
    past = action.tx.past_trips(action.now, MAX_PAST_TRIPS_LISTED) if include_past else []
    return past + action.tx.upcoming_trips(action.now)


def _require_future(action: Action, starts_at: datetime) -> None:
    if starts_at <= action.now:
        raise Refused(Refusal.INVALID, "starts_at must be in the future")


def _set_contacts(action: Action, trip_id: int, member_ids: tuple[int, ...]) -> None:
    for member_id in member_ids:
        member = action.tx.member(member_id)
        if member is None or not (member.active and member.organiser):
            raise Refused(Refusal.INVALID, "every contact must be a current organiser")
    action.tx.set_contacts(trip_id, member_ids)


def _signed_up(action: Action, trip_id: int) -> list[Member]:
    return [action.member(b.member_id) for b in action.tx.bookings(trip_id)]

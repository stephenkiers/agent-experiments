"""Setting up, changing, cancelling and viewing trips.

Every function also fails as ``Context.work`` does.
"""

from dataclasses import dataclass, replace
from datetime import datetime

from club import bookings, rules, settling
from club.context import Context
from club.errors import Conflict, Invalid, NotFound
from club.models import Booking, BookingStatus, Member, Trip

MAX_TRIPS = 5000


@dataclass(frozen=True)
class TripChange:
    """The fields an organiser asked to change; None means leave alone."""

    title: str | None
    starts_at: datetime | None
    places: int | None
    contacts: list[int] | None


@dataclass(frozen=True)
class TripView:
    """A trip with what one particular member may see of it."""

    trip: Trip
    bookings: list[Booking]
    contact_ids: list[int]


def create(
    context: Context,
    organiser: Member,
    title: str,
    starts_at: datetime,
    places: int,
    request_key: str | None,
) -> int:
    """Create a trip, with its creator as its contact.

    ``organiser`` must be an organiser. A repeated ``request_key`` returns the trip
    it made the first time. Raises Invalid if the start is not in the future, and
    Conflict at the trip limit.
    """
    with context.work() as (records, now):
        if request_key is not None:
            earlier = records.trip_by_request_key(request_key)
            if earlier is not None:
                return earlier.id
        if starts_at <= now:
            raise Invalid("starts_at must be in the future")
        if records.trip_count() >= MAX_TRIPS:
            raise Conflict("the trip limit has been reached")
        trip_id = records.add_trip(title, starts_at, places, request_key)
        records.set_contacts(trip_id, [organiser.id])
        return trip_id


def change(context: Context, trip_id: int, request: TripChange) -> None:
    """Apply an organiser's changes. The caller must have checked they are one.

    A new start time is emailed to everyone on the trip and reminders start over.
    Cutting places removes nobody. Raises NotFound, Conflict if the trip is
    cancelled or started, and Invalid for a start in the past or a contact who is
    not a current organiser.
    """
    with context.work() as (records, now):
        old = bookings.open_trip(records, trip_id, now)
        if request.starts_at is not None and request.starts_at <= now:
            raise Invalid("starts_at must be in the future")
        if request.contacts is not None:
            for member_id in request.contacts:
                member = records.member(member_id)
                if member is None or not member.active or not member.organiser:
                    raise Invalid("contacts must all be current organisers")
            records.set_contacts(trip_id, request.contacts)
        new = replace(
            old,
            title=old.title if request.title is None else request.title,
            starts_at=old.starts_at if request.starts_at is None else request.starts_at,
            places=old.places if request.places is None else request.places,
        )
        before = settling.snapshot(records, old)
        records.update_trip(new)
        if new.starts_at != old.starts_at:
            records.forget_reminders(trip_id)
            for booking in records.bookings(trip_id):
                email = context.writer.rescheduled(new, booking.member, old.starts_at)
                records.queue_email(email)
        settling.settle(context, records, new, before, now)


def cancel(context: Context, trip_id: int) -> None:
    """Cancel and tell everyone on the trip. Repeating it changes nothing.

    The caller must have checked for an organiser. Raises NotFound, or Conflict if
    the trip has started.
    """
    with context.work() as (records, now):
        trip = records.trip(trip_id)
        if trip is None:
            raise NotFound("no such trip")
        if trip.cancelled:
            return
        if rules.has_started(trip, now):
            raise Conflict("this trip has already started")
        records.update_trip(replace(trip, cancelled=True))
        for booking in records.bookings(trip_id):
            records.queue_email(context.writer.cancelled(trip, booking.member))


def view(context: Context, trip_id: int) -> TripView:
    """Raises NotFound for an unknown trip."""
    with context.work() as (records, _now):
        trip = records.trip(trip_id)
        if trip is None:
            raise NotFound("no such trip")
        contact_ids = [member.id for member in records.contacts(trip_id)]
        return TripView(trip, records.bookings(trip_id), contact_ids)


def listing(context: Context, include_past: bool) -> list[tuple[Trip, int]]:
    """Trips in start order with their places taken; started ones only if asked for."""
    with context.work() as (records, now):
        return [
            (trip, rules.places_taken(records.bookings(trip.id)))
            for trip in records.trips()
            if include_past or not rules.has_started(trip, now)
        ]


def names_seen_by(viewer: Member, shown: list[Booking]) -> list[str] | None:
    """Who else is going, as first name and initial, guests included.

    None for a member without a place: they see only the number going.
    """
    going = [each for each in shown if each.status is BookingStatus.GOING]
    if all(each.member.id != viewer.id for each in going):
        return None
    names: list[str] = []
    for booking in going:
        if booking.member.id != viewer.id:
            names.append(rules.short_name(booking.member.name))
            if booking.guest_name is not None:
                names.append(rules.short_name(booking.guest_name))
    return names

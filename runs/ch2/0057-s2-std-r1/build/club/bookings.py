"""Signing up, dropping out and accepting a place.

``actor`` is the logged-in member; ``member_id`` is whom the call is about. Every
function raises Forbidden if a non-organiser acts for someone else, NotFound for
an unknown trip or member, Conflict if the trip is cancelled or has started, and
also fails as ``Context.work`` does.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from club import accounts, rules, settling
from club.context import Context
from club.errors import Conflict, NotFound
from club.models import Booking, BookingStatus, Member, Trip
from club.store import Records


class GuestChange(Enum):
    KEEP = "keep"
    """The call said nothing about a guest."""


GuestRequest = str | None | GuestChange
"""A name to bring that guest, None to bring nobody, or KEEP."""


@dataclass(frozen=True)
class Standing:
    status: BookingStatus
    position: int | None
    """Place in the waiting list, from 1; None when going."""


def open_trip(records: Records, trip_id: int, now: datetime) -> Trip:
    """Raises NotFound for an unknown trip, Conflict if cancelled or started."""
    trip = records.trip(trip_id)
    if trip is None:
        raise NotFound("no such trip")
    if trip.cancelled:
        raise Conflict("this trip has been cancelled")
    if rules.has_started(trip, now):
        raise Conflict("this trip has already started")
    return trip


def _subject(records: Records, actor: Member, member_id: int | None) -> Member:
    """Read inside the transaction, so a member removed meanwhile cannot be booked."""
    if member_id is not None and member_id != actor.id:
        accounts.require_organiser(actor)
        return accounts.current_member(records, member_id)
    return accounts.current_member(records, actor.id)


def _standing(records: Records, trip_id: int, member_id: int) -> Standing:
    ahead = 0
    for booking in records.bookings(trip_id):
        waits = booking.status is BookingStatus.WAITING
        if booking.member.id == member_id:
            return Standing(booking.status, ahead + 1 if waits else None)
        ahead += waits
    raise NotFound("not signed up for this trip")


def sign_up(
    context: Context,
    actor: Member,
    trip_id: int,
    member_id: int | None,
    guest: GuestRequest,
) -> Standing:
    """Sign up, or change the guest on an existing booking. Repeating it changes nothing.

    Also raises Conflict if a guest is added when there is no place for them; the
    booking is then left as it was.
    """
    with context.work() as (records, now):
        member = _subject(records, actor, member_id)
        trip = open_trip(records, trip_id, now)
        before = settling.snapshot(records, trip)
        booking = records.booking(trip.id, member.id)
        if booking is None:
            guest_name = None if guest is GuestChange.KEEP else guest
            size = 1 if guest_name is None else 2
            bookings = records.bookings(trip.id)
            status = (
                BookingStatus.GOING
                if rules.may_take(trip, bookings, size)
                else BookingStatus.WAITING
            )
            records.add_booking(trip.id, member.id, guest_name, status)
        elif guest is GuestChange.KEEP or guest == booking.guest_name:
            return _standing(records, trip.id, member.id)
        else:
            _change_guest(records, trip, booking, guest)
        settling.settle(context, records, trip, before, now)
        after = records.booking(trip.id, member.id)
        if after is None:
            raise NotFound("not signed up for this trip")
        records.queue_email(context.writer.booking(trip, after, member.id != actor.id))
        return _standing(records, trip.id, member.id)


def _change_guest(records: Records, trip: Trip, booking: Booking, guest: str | None) -> None:
    if booking.guest_name is None:
        bookings = records.bookings(trip.id)
        has_room = (
            rules.may_take(trip, bookings, 1)
            if booking.status is BookingStatus.GOING
            else rules.free_places(trip, bookings) >= 1
        )
        if not has_room:
            raise Conflict(
                "there is no place for a guest on this trip; your own booking is unchanged"
            )
    records.set_guest(booking.id, guest)


def drop_out(context: Context, actor: Member, trip_id: int, member_id: int | None) -> None:
    """Give up a place or a wait, with any guest. Does nothing if not signed up."""
    with context.work() as (records, now):
        member = _subject(records, actor, member_id)
        trip = open_trip(records, trip_id, now)
        booking = records.booking(trip.id, member.id)
        if booking is None:
            return
        before = settling.snapshot(records, trip)
        records.delete_booking(booking.id)
        records.queue_email(context.writer.dropout(trip, member, member.id != actor.id))
        settling.settle(context, records, trip, before, now)


def accept(context: Context, actor: Member, trip_id: int, member_id: int | None) -> Standing:
    """Take a free place from the waiting list. Repeating it changes nothing.

    Also raises Conflict if not on the waiting list, or too few places are free.
    """
    with context.work() as (records, now):
        member = _subject(records, actor, member_id)
        trip = open_trip(records, trip_id, now)
        booking = records.booking(trip.id, member.id)
        if booking is None:
            raise Conflict("you are not on the waiting list for this trip")
        if booking.status is BookingStatus.WAITING:
            if booking.size > rules.free_places(trip, records.bookings(trip.id)):
                raise Conflict("there is no place free for you; you are still waiting")
            records.set_going(booking.id)
            after = records.booking(trip.id, member.id)
            if after is None:
                raise NotFound("not signed up for this trip")
            records.queue_email(context.writer.booking(trip, after, member.id != actor.id))
        return _standing(records, trip.id, member.id)

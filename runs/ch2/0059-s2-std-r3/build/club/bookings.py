"""Signing up, dropping out, accepting a place and moving people up.

Every function may raise sqlite3.Error from storage, besides the refusals it names.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from enum import Enum, auto

from club import messages, rules
from club.action import Action
from club.errors import Refusal, Refused
from club.models import Booking, BookingStatus, Member, Trip


class GuestChoice(Enum):
    UNCHANGED = auto()
    NONE = auto()
    NAMED = auto()


@dataclass(frozen=True)
class GuestRequest:
    choice: GuestChoice
    name: str | None = None


@dataclass(frozen=True)
class Standing:
    status: BookingStatus
    position: int | None  # place in the queue, for people waiting


def sign_up(action: Action, trip_id: int, member_id: int, guest: GuestRequest) -> Standing:
    """Book a member on a trip, or change the guest on their booking.

    Repeating a request changes nothing. Refused(NOT_FOUND) for an unknown trip or
    member; Refused(CONFLICT) if the trip is cancelled or started, the member has been
    removed, or there is no room to add a guest.
    """
    trip = _open_trip(action, trip_id)
    member = action.member(member_id)
    if not member.active:
        raise Refused(Refusal.CONFLICT, "this member has been removed from the club")
    all_bookings = action.tx.bookings(trip.id)
    booking = _find(all_bookings, member.id)
    if booking is None:
        _add(action, trip, member, guest.name, all_bookings)
    elif guest.choice is not GuestChoice.UNCHANGED and guest.name != booking.guest_name:
        _change_guest(action, trip, member, booking, guest.name, all_bookings)
    return _standing(action, trip.id, member.id)


def drop_out(action: Action, trip_id: int, member_id: int) -> None:
    """Take a member and any guest off a trip. Does nothing if they are not on it.

    Refused(NOT_FOUND) for an unknown trip or member; Refused(CONFLICT) if the trip is
    cancelled or started.
    """
    trip = _open_trip(action, trip_id)
    member = action.member(member_id)
    booking = _find(action.tx.bookings(trip.id), member.id)
    if booking is None:
        return
    action.tx.delete_booking(booking.id)
    action.tx.queue_mail(messages.dropped_out(member, trip, action.config.timezone))
    if booking.status is BookingStatus.GOING:
        fill_places(action, trip)


def accept(action: Action, trip_id: int, member_id: int) -> Standing:
    """A waiting member takes a free place. Repeating it changes nothing.

    Refused(NOT_FOUND) for an unknown trip; Refused(CONFLICT) if the trip is cancelled
    or started, the member is not on it, or the place has gone.
    """
    trip = _open_trip(action, trip_id)
    member = action.member(member_id)
    all_bookings = action.tx.bookings(trip.id)
    booking = _find(all_bookings, member.id)
    if booking is None:
        raise Refused(Refusal.CONFLICT, "you are not on the waiting list for this trip")
    if booking.status is BookingStatus.WAITING:
        if booking.size > rules.places_free(trip, all_bookings):
            raise Refused(Refusal.CONFLICT, "sorry, there is no place free for you")
        going = replace(booking, status=BookingStatus.GOING)
        action.tx.save_booking(going)
        action.tx.queue_mail(messages.booking_state(member, going, trip, action.config.timezone))
    return _standing(action, trip.id, member.id)


def fill_places(action: Action, trip: Trip) -> None:
    """Deal with places that may have come free on a trip.

    Normally the waiting list moves up in order. In the late window nobody is moved;
    everyone waiting who would fit is emailed and the first to accept gets the place.
    Does nothing for a cancelled or started trip.
    """
    if trip.cancelled or rules.has_started(trip, action.now):
        return
    all_bookings = action.tx.bookings(trip.id)
    free = rules.places_free(trip, all_bookings)
    zone = action.config.timezone
    if rules.in_late_window(trip, action.now, action.config.late_window_hours):
        for booking in rules.offer_recipients(all_bookings, free):
            member = action.member(booking.member_id)
            action.tx.queue_mail(messages.place_offered(member, trip, zone))
        return
    for booking in rules.promotions(all_bookings, free):
        going = replace(booking, status=BookingStatus.GOING)
        action.tx.save_booking(going)
        member = action.member(booking.member_id)
        action.tx.queue_mail(messages.moved_up(member, going, trip, zone))


def release_all(action: Action, member_id: int) -> None:
    """Free a removed member's bookings on trips that have not started or been cancelled."""
    for trip in action.tx.upcoming_trips(action.now):
        booking = _find(action.tx.bookings(trip.id), member_id)
        if booking is None or trip.cancelled:
            continue
        action.tx.delete_booking(booking.id)
        if booking.status is BookingStatus.GOING:
            fill_places(action, trip)


def _open_trip(action: Action, trip_id: int) -> Trip:
    trip = action.trip(trip_id)
    if trip.cancelled:
        raise Refused(Refusal.CONFLICT, "this trip has been cancelled")
    if rules.has_started(trip, action.now):
        raise Refused(Refusal.CONFLICT, "this trip has already started")
    return trip


def _find(all_bookings: Sequence[Booking], member_id: int) -> Booking | None:
    return next((b for b in all_bookings if b.member_id == member_id), None)


def _add(
    action: Action,
    trip: Trip,
    member: Member,
    guest_name: str | None,
    all_bookings: Sequence[Booking],
) -> None:
    size = 1 if guest_name is None else 2
    fits = size <= rules.places_free(trip, all_bookings)
    status = BookingStatus.GOING if fits else BookingStatus.WAITING
    action.tx.add_booking(trip.id, member.id, status, guest_name)
    booking = _find(action.tx.bookings(trip.id), member.id)
    assert booking is not None  # added just above, in this transaction
    action.tx.queue_mail(messages.booking_state(member, booking, trip, action.config.timezone))


def _change_guest(
    action: Action,
    trip: Trip,
    member: Member,
    booking: Booking,
    guest_name: str | None,
    all_bookings: Sequence[Booking],
) -> None:
    changed = replace(booking, guest_name=guest_name)
    adding = booking.guest_name is None and guest_name is not None
    if adding:
        # A guest never waits alone: there must be room for them now. Someone still
        # waiting needs room for both, and then takes it.
        needed = 1 if booking.status is BookingStatus.GOING else changed.size
        if needed > rules.places_free(trip, all_bookings):
            raise Refused(
                Refusal.CONFLICT,
                "there is no room for a guest on this trip; your booking is unchanged",
            )
        changed = replace(changed, status=BookingStatus.GOING)
    action.tx.save_booking(changed)
    action.tx.queue_mail(messages.booking_state(member, changed, trip, action.config.timezone))
    if guest_name is None:
        fill_places(action, trip)


def _standing(action: Action, trip_id: int, member_id: int) -> Standing:
    all_bookings = action.tx.bookings(trip_id)
    for position, booking in enumerate(rules.waiting_list(all_bookings), start=1):
        if booking.member_id == member_id:
            return Standing(BookingStatus.WAITING, position)
    return Standing(BookingStatus.GOING, None)

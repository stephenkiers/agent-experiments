"""Sign-ups, drop-outs and the waiting list.

Places rules:
  * A booking is a member plus their guests; they always go or wait together.
  * Until the late window (the last late_window_hours before the start), a free place goes
    at once to the first booking on the waiting list that fits.
  * In the late window nothing moves by itself: everyone waiting is emailed and the first
    to accept gets the place. While someone waiting fits, newcomers cannot take it: they
    join the list and may accept only after a head start for those already there.
"""
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from .errors import Conflict, Forbidden, NotFound
from .models import Booking, BookingStatus, LogAction, MailKind, Member, Seat, Trip
from .notify import email_member_about_trip, email_trip_organisers
from .parsing import BookingRequest
from .reminders import withdraw_unsent_reminder
from .unit import Unit


def require_trip(unit: Unit, trip_id: int) -> Trip:
    """Raises NotFound."""
    trip = unit.repo.trip(trip_id)
    if trip is None:
        raise NotFound("There is no such trip.")
    return trip


def require_open_trip(unit: Unit, trip_id: int) -> Trip:
    """A trip that can still be booked. Raises NotFound or Conflict."""
    trip = require_trip(unit, trip_id)
    if trip.cancelled:
        raise Conflict("This trip has been cancelled.")
    if unit.now >= trip.starts_at:
        raise Conflict("This trip has already started.")
    return trip


def in_late_window(unit: Unit, trip: Trip) -> bool:
    return unit.now >= trip.starts_at - timedelta(hours=unit.settings.late_window_hours)


def places_taken(unit: Unit, trip_id: int) -> int:
    return sum(s.booking.places for s in unit.repo.seats(trip_id, BookingStatus.GOING))


def free_places(unit: Unit, trip: Trip) -> int:
    """Negative when the number of places has been cut below the number going."""
    return trip.places - places_taken(unit, trip.id)


def waiting_list(unit: Unit, trip_id: int) -> List[Seat]:
    return unit.repo.seats(trip_id, BookingStatus.WAITING)


def _someone_waiting_fits(unit: Unit, trip: Trip) -> bool:
    free = free_places(unit, trip)
    return any(s.booking.places <= free for s in waiting_list(unit, trip.id))


def _is_held(unit: Unit, booking: Booking) -> bool:
    return booking.accept_from is not None and unit.now < booking.accept_from


def may_accept_now(unit: Unit, trip: Trip, booking: Booking) -> bool:
    """False while a newcomer must let someone who was already waiting go first."""
    if not _is_held(unit, booking):
        return True
    free = free_places(unit, trip)
    return not any(s.booking.places <= free and not _is_held(unit, s.booking)
                   for s in waiting_list(unit, trip.id) if s.booking.id != booking.id)


def member_being_acted_for(unit: Unit, request: BookingRequest) -> Member:
    """Yourself, or for organisers anyone active. Raises Forbidden or NotFound."""
    assert unit.actor is not None
    if request.member_id is None or request.member_id == unit.actor.id:
        return unit.actor
    if not unit.actor.organiser:
        raise Forbidden("Only an organiser can do that for someone else.")
    member = unit.repo.active_member(request.member_id)
    if member is None:
        raise NotFound("There is no such member.")
    return member


# --- moving the waiting list ---------------------------------------------------------------

def fill_free_places(unit: Unit, trip_id: int, free_before: int, left: str = "") -> None:
    """Call after any change to a trip's places or bookings, in the same transaction.

    free_before is the number free before the change. left names someone who has just
    given up a place, so that the organisers can be told in the late window.
    """
    trip = require_trip(unit, trip_id)
    if trip.cancelled or unit.now >= trip.starts_at:
        return
    if not in_late_window(unit, trip):
        _promote_from_waiting_list(unit, trip)
        return
    free = free_places(unit, trip)
    offered = free > max(free_before, 0) and bool(waiting_list(unit, trip.id))
    if offered:
        _offer_to_waiting_list(unit, trip)
    if offered or left:
        _tell_organisers_of_late_change(unit, trip, left)


def _promote_from_waiting_list(unit: Unit, trip: Trip) -> None:
    while True:
        free = free_places(unit, trip)
        # Someone whose guests do not fit is passed over but keeps their place in line.
        next_up = next((s for s in waiting_list(unit, trip.id) if s.booking.places <= free), None)
        if next_up is None:
            return
        unit.repo.save_booking(
            replace(next_up.booking, status=BookingStatus.GOING, accept_from=None))
        unit.record(LogAction.PROMOTED, trip.id, next_up.member.id)
        email_member_about_trip(unit, MailKind.PROMOTED, next_up.member.id, trip)


def _email_place_free(unit: Unit, trip: Trip, seat: Seat) -> None:
    free = free_places(unit, trip)
    kind = (MailKind.PLACE_FREE if seat.booking.places <= free
            else MailKind.PLACE_FREE_WITH_GUEST)
    email_member_about_trip(unit, kind, seat.member.id, trip, free=str(free))


def _offer_to_waiting_list(unit: Unit, trip: Trip) -> None:
    for seat in waiting_list(unit, trip.id):
        unit.repo.save_booking(replace(seat.booking, accept_from=None))  # all equal now
        _email_place_free(unit, trip, seat)


def _tell_organisers_of_late_change(unit: Unit, trip: Trip, left: str) -> None:
    waiting = waiting_list(unit, trip.id)
    names = "\n".join(f"  {n}. {s.member.name}" for n, s in enumerate(waiting, 1))
    email_trip_organisers(
        unit, MailKind.LATE_PLACE_ORGANISER, trip,
        what=f"{left} has given up a place." if left else "A place has come free.",
        free=str(max(free_places(unit, trip), 0)),
        waiting=f"Waiting, in order:\n{names}" if waiting else "Nobody is on the waiting list.")


def offer_to_held_newcomers(unit: Unit) -> None:
    """Timed work: email newcomers once their wait is over and a place is still free."""
    for held in unit.repo.held_bookings(unit.now):
        trip = require_trip(unit, held.trip_id)
        member = unit.repo.active_member(held.member_id)
        fits = held.places <= free_places(unit, trip)
        if member and fits and may_accept_now(unit, trip, held):
            unit.repo.save_booking(replace(held, accept_from=None))
            _email_place_free(unit, trip, Seat(held, member))
        elif not _is_held(unit, held):
            unit.repo.save_booking(replace(held, accept_from=None))


def release_places_of_member(unit: Unit, member: Member) -> None:
    """Free a removed member's places on trips that have not started."""
    for trip_id in unit.repo.upcoming_trip_ids_of(member.id, unit.now):
        booking = unit.repo.booking(trip_id, member.id)
        if booking is None:
            continue
        free_before = free_places(unit, require_trip(unit, trip_id))
        unit.repo.delete_booking(booking.id)
        unit.record(LogAction.DROPPED_OUT, trip_id, member.id,
                    detail={"reason": "member removed from the club"})
        fill_free_places(unit, trip_id, free_before,
                         left=member.name if booking.status is BookingStatus.GOING else "")


# --- sign up, accept, drop out -------------------------------------------------------------

def _record_and_notify_booking_change(unit: Unit, member: Member, trip: Trip,
                                      action: LogAction,
                                      detail: Optional[Dict[str, object]] = None) -> None:
    """Log the change, and email the member if someone else made it."""
    assert unit.actor is not None
    unit.record(action, trip.id, member.id, detail)
    if member.id == unit.actor.id:
        return
    booking = unit.repo.booking(trip.id, member.id)
    if booking is None:
        email_member_about_trip(unit, MailKind.DROPPED_BY_ORGANISER, member.id, trip)
        return
    summary = ("You have a place." if booking.status is BookingStatus.GOING else
               f"You are number {waiting_position(unit, booking)} on the waiting list.")
    if booking.guests:
        summary += f" Your booking includes your guest: {', '.join(booking.guests)}."
    email_member_about_trip(unit, MailKind.BOOKED_BY_ORGANISER, member.id, trip, summary=summary)


def waiting_position(unit: Unit, booking: Booking) -> int:
    queue = [s.booking.id for s in waiting_list(unit, booking.trip_id)]
    return queue.index(booking.id) + 1


def sign_up(unit: Unit, trip_id: int, request: BookingRequest) -> Booking:
    """Book a place, or on an existing booking add or rename a guest.

    Raises NotFound, Forbidden or Conflict.
    """
    trip = require_open_trip(unit, trip_id)
    member = member_being_acted_for(unit, request)
    assert unit.actor is not None
    if request.over_limit and not unit.actor.organiser:
        raise Forbidden("Only an organiser can go over the limit.")
    booking = unit.repo.booking(trip_id, member.id)
    if booking is None:
        _make_new_booking(unit, trip, member, request)
    else:
        _change_existing_booking(unit, trip, member, booking, request)
    return _require_booking(unit, trip_id, member.id)


def _require_booking(unit: Unit, trip_id: int, member_id: int) -> Booking:
    booking = unit.repo.booking(trip_id, member_id)
    if booking is None:
        raise Conflict("There is no booking for this trip.")
    return booking


def _booking_detail(request: BookingRequest, status: BookingStatus,
                    guests: Tuple[str, ...]) -> Dict[str, object]:
    detail: Dict[str, object] = {"status": status.value, "guests": list(guests)}
    if request.over_limit:
        detail["over_limit"] = True
    return detail


def _make_new_booking(unit: Unit, trip: Trip, member: Member, request: BookingRequest) -> None:
    guests = (request.guest_name,) if request.guest_name else ()
    if len(guests) > unit.settings.guests_per_member:
        raise Conflict("Guests cannot be brought at the moment.")
    reserved = in_late_window(unit, trip) and _someone_waiting_fits(unit, trip)
    fits = 1 + len(guests) <= free_places(unit, trip)
    going = request.over_limit or (fits and not reserved)
    status = BookingStatus.GOING if going else BookingStatus.WAITING
    accept_from = _head_start_ends(unit, trip) if reserved and not going else None
    unit.repo.add_booking(trip.id, member.id, status, guests, accept_from)
    _record_and_notify_booking_change(unit, member, trip, LogAction.SIGNED_UP,
                                      _booking_detail(request, status, guests))


def _head_start_ends(unit: Unit, trip: Trip) -> datetime:
    """Never later than half way to the start, so that the seat can still be used."""
    head_start = timedelta(minutes=unit.settings.late_offer_head_start_minutes)
    return unit.now + min(head_start, (trip.starts_at - unit.now) / 2)


def _guests_after(unit: Unit, booking: Booking, name: Optional[str]) -> Tuple[str, ...]:
    """The guest list once `name` is added; with a limit of one, a new name replaces."""
    limit = unit.settings.guests_per_member
    if not name or name in booking.guests:
        return booking.guests
    if limit == 1 and len(booking.guests) == limit:
        return (name,)
    if len(booking.guests) >= limit:
        raise Conflict("No more guests can be added to this booking.")
    return booking.guests + (name,)


def _check_room_for_guest(unit: Unit, trip: Trip, booking: Booking) -> None:
    if booking.status is BookingStatus.WAITING or free_places(unit, trip) < 1:
        raise Conflict("There is no room to add a guest. Your booking is unchanged.")
    if in_late_window(unit, trip) and _someone_waiting_fits(unit, trip):
        raise Conflict("The free place has been offered to the waiting list, so a guest cannot "
                       "be added. Your booking is unchanged.")


def _change_existing_booking(unit: Unit, trip: Trip, member: Member, booking: Booking,
                             request: BookingRequest) -> None:
    guests = _guests_after(unit, booking, request.guest_name)
    if len(guests) > len(booking.guests) and not request.over_limit:
        _check_room_for_guest(unit, trip, booking)
    status = BookingStatus.GOING if request.over_limit else booking.status
    if (guests, status) == (booking.guests, booking.status):
        return
    accept_from = None if status is BookingStatus.GOING else booking.accept_from
    unit.repo.save_booking(
        replace(booking, status=status, guests=guests, accept_from=accept_from))
    _record_and_notify_booking_change(unit, member, trip, LogAction.BOOKING_CHANGED,
                                      _booking_detail(request, status, guests))


def accept_free_place(unit: Unit, trip_id: int, request: BookingRequest) -> Booking:
    """Move from the waiting list into a free place. Raises NotFound, Forbidden, Conflict.

    An organiser acting for someone else is not bound by the head start.
    """
    trip = require_open_trip(unit, trip_id)
    member = member_being_acted_for(unit, request)
    booking = unit.repo.booking(trip_id, member.id)
    if booking is None:
        raise Conflict("You are not on the waiting list for this trip.")
    if booking.status is BookingStatus.GOING:
        return booking
    if booking.places > free_places(unit, trip):
        raise Conflict("Sorry, there is no room for your booking now. "
                       "You are still on the waiting list.")
    assert unit.actor is not None
    if (member.id == unit.actor.id and booking.accept_from is not None
            and not may_accept_now(unit, trip, booking)):
        until = booking.accept_from.astimezone(unit.settings.zone)
        raise Conflict(f"People who were already waiting have first chance until "
                       f"{until:%H:%M}. You are still on the waiting list.")
    unit.repo.save_booking(replace(booking, status=BookingStatus.GOING, accept_from=None))
    _record_and_notify_booking_change(unit, member, trip, LogAction.ACCEPTED)
    return _require_booking(unit, trip_id, member.id)


def drop_out(unit: Unit, trip_id: int, request: BookingRequest) -> None:
    """Leave a trip, or with guest_only keep your place. Raises NotFound, Forbidden,
    Conflict."""
    trip = require_open_trip(unit, trip_id)
    member = member_being_acted_for(unit, request)
    booking = unit.repo.booking(trip_id, member.id)
    if booking is None:
        raise Conflict("There is no booking for this trip to drop out of.")
    if request.guest_only:
        _remove_guests(unit, trip, member, booking, request.guest_name)
        return
    free_before = free_places(unit, trip)
    unit.repo.delete_booking(booking.id)
    withdraw_unsent_reminder(unit, trip_id, member.id)
    _record_and_notify_booking_change(unit, member, trip, LogAction.DROPPED_OUT,
                                      {"was": booking.status.value})
    fill_free_places(unit, trip_id, free_before,
                     left=member.name if booking.status is BookingStatus.GOING else "")


def _remove_guests(unit: Unit, trip: Trip, member: Member, booking: Booking,
                   name: Optional[str]) -> None:
    """Remove the named guest, or all of them."""
    if not booking.guests or (name and name not in booking.guests):
        raise Conflict("There is no such guest on this booking.")
    left = tuple(g for g in booking.guests if g != name) if name else ()
    removed = [g for g in booking.guests if g not in left]
    free_before = free_places(unit, trip)
    smaller = replace(booking, guests=left)
    unit.repo.save_booking(smaller)
    assert unit.actor is not None
    unit.record(LogAction.GUEST_REMOVED, trip.id, member.id, {"guests": removed})
    if member.id != unit.actor.id:
        email_member_about_trip(unit, MailKind.GUEST_REMOVED_BY_ORGANISER, member.id, trip)
    going = booking.status is BookingStatus.GOING
    fill_free_places(unit, trip.id, free_before,
                     left=f"A guest of {member.name}" if going else "")
    if not going:
        _tell_if_booking_now_fits(unit, trip, member, booking, smaller)


def _tell_if_booking_now_fits(unit: Unit, trip: Trip, member: Member, before: Booking,
                              after: Booking) -> None:
    """In the late window a waiting booking can shrink to fit a place that was already free."""
    free = free_places(unit, trip)
    if not (in_late_window(unit, trip) and after.places <= free < before.places):
        return
    if may_accept_now(unit, trip, after):
        _email_place_free(unit, trip, Seat(after, member))
    _tell_organisers_of_late_change(unit, trip, left="")

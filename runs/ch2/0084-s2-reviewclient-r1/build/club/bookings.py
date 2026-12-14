"""Sign-ups, drop-outs, the waiting list and reminders. The rules themselves are in rules.py.

The functions that change bookings raise Refused (409) when the trip or booking does not
allow it, and sqlite3.Error if the database fails. The caller's unit must then roll back.
`member_id` must be a current member, and `actor` whoever is doing it (maybe the same).
"""

from __future__ import annotations

from dataclasses import dataclass

from . import notices, rules, times, validate
from .app import Unit
from .errors import NotAMember, Refused
from .models import Action, Booking, BookingStatus, MailKind, Member, Trip


@dataclass(frozen=True)
class Standing:
    """Where someone's booking stands."""

    status: BookingStatus
    position: int | None = None      # place in the queue, from 1, if waiting

    def as_reply(self) -> dict[str, object]:
        """The JSON form: status, and position if waiting."""
        if self.position is None:
            return {"status": self.status.value}
        return {"status": self.status.value, "position": self.position}


# --- reading ---------------------------------------------------------------

def standing(unit: Unit, trip_id: int, member_id: int) -> Standing | None:
    """None if the member has no booking on the trip."""
    booking = unit.store.booking(trip_id, member_id)
    if not booking:
        return None
    if booking.status is BookingStatus.GOING:
        return Standing(booking.status)
    queue = [booking.member.id for booking in unit.store.bookings(trip_id, BookingStatus.WAITING)]
    return Standing(booking.status, queue.index(member_id) + 1)


def places_taken(unit: Unit, trip_id: int) -> int:
    """Members and guests with a place. Raises sqlite3.Error."""
    return sum(booking.size for booking in unit.store.bookings(trip_id, BookingStatus.GOING))


def free_places(unit: Unit, trip: Trip) -> int:
    """Negative when a trip is over-full."""
    return rules.free_places(trip.places, unit.store.bookings(trip.id, BookingStatus.GOING))


def has_started(unit: Unit, trip: Trip) -> bool:
    """Whether the trip's start time has been reached."""
    return times.parse(trip.starts_at) <= unit.now


def in_late_window(unit: Unit, trip: Trip) -> bool:
    """Whether freed places must now be accepted rather than given."""
    return rules.in_late_window(unit.now, times.parse(trip.starts_at),
                                unit.settings.late_window_hours)


def check_open(unit: Unit, trip: Trip) -> None:
    """Raises Refused if the trip is cancelled or has started."""
    if trip.cancelled:
        raise Refused("This trip has been cancelled.")
    if has_started(unit, trip):
        raise Refused("This trip has already started.")


def _existing(unit: Unit, trip_id: int, member_id: int, refusal: str) -> Booking:
    booking = unit.store.booking(trip_id, member_id)
    if not booking:
        raise Refused(refusal)
    return booking


def _reserved(unit: Unit, trip: Trip, member_id: int, free: int) -> bool:
    waiting = unit.store.bookings(trip.id, BookingStatus.WAITING)
    return rules.reserved_for_waiting(in_late_window(unit, trip), free, waiting, member_id)


# --- telling people --------------------------------------------------------

def _by_line(actor: Member, member_id: int) -> str:
    return "" if actor.id == member_id else "An organiser did this for you."


def _tell_standing(unit: Unit, actor: Member, trip: Trip, member_id: int) -> None:
    """Email the member the state their booking is now in."""
    booking = _existing(unit, trip.id, member_id, "There is no booking on this trip.")
    notices.tell(unit, trip, member_id, MailKind.for_status(booking.status),
                 by_line=_by_line(actor, member_id))


def _offer(unit: Unit, trip: Trip, member_id: int) -> None:
    notices.tell(unit, trip, member_id, MailKind.PLACE_FREE, free=free_places(unit, trip))


# --- moving people ---------------------------------------------------------

def promote(unit: Unit, trip: Trip) -> None:
    """Hand free places down the waiting list. Does nothing when it must not."""
    if trip.cancelled or has_started(unit, trip) or in_late_window(unit, trip):
        return
    waiting = unit.store.bookings(trip.id, BookingStatus.WAITING)
    for booking in rules.promotions(free_places(unit, trip), waiting):
        unit.store.give_place(trip.id, booking.member.id)
        unit.log(None, Action.PROMOTED, booking.member.id, trip.id)
        if booking.member.active:
            notices.tell(unit, trip, booking.member.id, MailKind.PROMOTED)


def settle(unit: Unit, trip: Trip, free_before: int) -> None:
    """Call after any change that may have freed places; `free_before` is the count before."""
    if trip.cancelled or has_started(unit, trip):
        return
    if not in_late_window(unit, trip):
        promote(unit, trip)
        return
    free = free_places(unit, trip)
    if free <= max(free_before, 0):
        return
    for booking in rules.who_fits(free, unit.store.bookings(trip.id, BookingStatus.WAITING)):
        if booking.member.active:
            _offer(unit, trip, booking.member.id)


# --- signing up ------------------------------------------------------------

def sign_up(unit: Unit, actor: Member, trip: Trip, member_id: int, guest_name: object = None,
            over_limit: bool = False) -> Standing:
    """Book a place (or a spot in the queue), or add a guest to an existing booking.

    `over_limit` gives a place even if there is none; the caller must have checked that
    `actor` may do that. Repeating a sign-up changes nothing. Also raises Refused (400)
    for a bad guest name.
    """
    check_open(unit, trip)
    guest = validate.person_name(guest_name, "guest_name", required=False)
    if guest and unit.settings.max_guests == 0:
        raise Refused("Guests cannot be brought on trips.")
    booking = unit.store.booking(trip.id, member_id)
    if booking:
        _change_booking(unit, actor, trip, booking, guest, over_limit)
    else:
        _create_booking(unit, actor, trip, member_id, guest, over_limit)
    result = standing(unit, trip.id, member_id)
    assert result is not None  # one was just made or already there
    return result


def _create_booking(unit: Unit, actor: Member, trip: Trip, member_id: int, guest: str,
                    over_limit: bool) -> None:
    guests = (guest,) if guest else ()
    size = 1 + len(guests)
    free = free_places(unit, trip)
    reserved = _reserved(unit, trip, member_id, free)
    status = rules.new_booking_status(size, free, reserved, over_limit)
    unit.store.insert_booking(trip.id, member_id, status, guests)
    action = (Action.SIGNED_UP if status is BookingStatus.GOING
              else Action.JOINED_WAITING_LIST)
    unit.log(actor, action, member_id, trip.id, {"guest_name": guest, "over_limit": over_limit})
    _tell_standing(unit, actor, trip, member_id)
    # Someone joining the queue while a place is free is offered it like the others.
    if status is BookingStatus.WAITING and in_late_window(unit, trip) and size <= free:
        _offer(unit, trip, member_id)


def _change_booking(unit: Unit, actor: Member, trip: Trip, booking: Booking, guest: str,
                    over_limit: bool) -> None:
    """A second sign-up: add a guest, or (over the limit) give a waiting booking a place."""
    adding = bool(guest) and guest not in booking.guests
    moving = over_limit and booking.status is BookingStatus.WAITING
    if not adding and not moving:
        return
    member_id = booking.member.id
    if adding:
        _add_guest(unit, trip, booking, guest, over_limit)
    if moving:
        unit.store.give_place(trip.id, member_id)
    unit.log(actor, Action.ADDED_GUEST if adding else Action.GAVE_PLACE, member_id, trip.id,
             {"guest_name": guest, "over_limit": over_limit})
    _tell_standing(unit, actor, trip, member_id)


def _add_guest(unit: Unit, trip: Trip, booking: Booking, guest: str,
               over_limit: bool) -> None:
    free = free_places(unit, trip)
    rules.check_guest_addition(booking, unit.settings.max_guests, free,
                               _reserved(unit, trip, booking.member.id, free), over_limit)
    unit.store.set_guests(trip.id, booking.member.id, (*booking.guests, guest))


def accept(unit: Unit, actor: Member, trip: Trip, member_id: int) -> Standing:
    """Take a free place from the waiting list. Accepting again changes nothing.

    Refused if the member is not on the list or no longer fits.
    """
    check_open(unit, trip)
    booking = _existing(unit, trip.id, member_id,
                        "You are not on the waiting list for this trip.")
    if booking.status is BookingStatus.GOING:
        return Standing(BookingStatus.GOING)  # clicked twice
    if booking.size > free_places(unit, trip):
        raise Refused("Sorry, there is no free place for you now. You are still on the list.")
    unit.store.give_place(trip.id, member_id)
    unit.log(actor, Action.ACCEPTED_PLACE, member_id, trip.id)
    _tell_standing(unit, actor, trip, member_id)
    if in_late_window(unit, trip):
        notices.tell_contacts(unit, trip, booking.member,
                              "has taken a free place from the waiting list")
    return Standing(BookingStatus.GOING)


# --- dropping out ----------------------------------------------------------

def drop_out(unit: Unit, actor: Member, trip: Trip, member_id: int,
             guest_only: bool = False) -> None:
    """Cancel a booking, or with `guest_only` just its guests. Refused if there is none."""
    check_open(unit, trip)
    booking = _existing(unit, trip.id, member_id,
                        "There is no booking on this trip to cancel.")
    free_before = free_places(unit, trip)
    if guest_only:
        _remove_guests(unit, actor, trip, booking)
        news = "is no longer bringing a guest"
    else:
        _cancel_booking(unit, actor, trip, booking)
        news = "has dropped out"
    late = in_late_window(unit, trip)
    if booking.status is BookingStatus.GOING and late:
        notices.tell_contacts(unit, trip, booking.member, news)
    settle(unit, trip, free_before)
    # Without the guest a waiting member may now fit a place that is already free.
    if (guest_only and late and booking.status is BookingStatus.WAITING
            and free_places(unit, trip) >= 1):
        _offer(unit, trip, member_id)


def _remove_guests(unit: Unit, actor: Member, trip: Trip, booking: Booking) -> None:
    if not booking.guests:
        raise Refused("There is no guest on this booking.")
    member_id = booking.member.id
    unit.store.set_guests(trip.id, member_id, ())
    unit.log(actor, Action.REMOVED_GUEST, member_id, trip.id,
             {"guests": list(booking.guests)})
    _tell_standing(unit, actor, trip, member_id)


def _cancel_booking(unit: Unit, actor: Member, trip: Trip, booking: Booking) -> None:
    member_id = booking.member.id
    _delete_booking(unit, actor, booking,
                    {"was": booking.status.value, "guests": list(booking.guests)})
    notices.tell(unit, trip, member_id, MailKind.DROPPED_OUT,
                 by_line=_by_line(actor, member_id))


def _delete_booking(unit: Unit, actor: Member, booking: Booking,
                    details: dict[str, object]) -> None:
    unit.store.delete_booking(booking.trip_id, booking.member.id)
    unit.log(actor, Action.DROPPED_OUT, booking.member.id, booking.trip_id, details)


def release_all(unit: Unit, actor: Member, member_id: int) -> None:
    """Free a removed member's places on future trips. They are not emailed."""
    for trip in unit.store.open_trips_booked_by(member_id, unit.now_iso()):
        booking = unit.store.booking(trip.id, member_id)
        if not booking:
            raise NotAMember(f"booking for member {member_id} vanished")
        free_before = free_places(unit, trip)
        _delete_booking(unit, actor, booking, {"reason": "removed from the club"})
        settle(unit, trip, free_before)


# --- timed work ------------------------------------------------------------

def do_timed_work(unit: Unit) -> None:
    """Promotions and reminders that are due. Safe to run at any time and as often as we
    like. Raises sqlite3.Error."""
    for trip in unit.store.upcoming_open_trips(unit.now_iso()):
        promote(unit, trip)  # catches up if the late window or a setting has changed
        _send_due_reminders(unit, trip)


def _send_due_reminders(unit: Unit, trip: Trip) -> None:
    settings = unit.settings
    due = rules.reminder_due_at(times.parse(trip.starts_at), settings.zone,
                                settings.reminder_days, settings.reminder_hour)
    if unit.now < due:
        return
    for booking in unit.store.bookings(trip.id, BookingStatus.GOING):
        member = booking.member
        if member.active and unit.store.record_reminder(trip.id, member.id, trip.starts_at):
            notices.tell(unit, trip, member.id, MailKind.REMINDER)

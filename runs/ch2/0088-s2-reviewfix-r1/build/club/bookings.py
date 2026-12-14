"""Places and the waiting list.

A booking is one member plus any guests; they get places together or wait
together. The queue is first come, first served.

Outside the late window a free place goes at once to the first party waiting
that fits; anyone too big to fit keeps their position. Inside it nobody is
moved automatically: everyone waiting is told and the first to accept gets it.
An over-full trip (places were reduced) has no free places until it drops below
the limit again.

The public functions taking (actor, member, trip) expect: `actor` is the logged
in member, `member` is an active member who is the actor or, if the actor is an
organiser, anyone; and `trip` was read in this transaction. The caller checks
that. All of them raise sqlite3.Error if the database fails, and the whole
transaction is then undone. Email is only queued, so mail failures cannot fail
them.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from . import limits, notices, reminders
from .context import Work
from .errors import Refused
from .models import Action, Booking, MailKind, Member, Recipient, Status, Trip


def guest_label(guests: tuple[str, ...]) -> str:
    return ", ".join(guests)


def _guest_line(guests: tuple[str, ...]) -> str:
    return f"Your guest: {guest_label(guests)}" if guests else ""


def places_taken(work: Work, trip_id: int) -> int:
    return sum(booking.size for booking in work.db.bookings(trip_id, Status.GOING))


def free_places(work: Work, trip: Trip) -> int:
    """Negative on an over-full trip."""
    return trip.places - places_taken(work, trip.id)


def in_late_window(work: Work, trip: Trip) -> bool:
    return work.now >= trip.starts_at - work.config.late_window_hours * limits.HOUR


def status(work: Work, trip_id: int, member_id: int) -> dict[str, Any] | None:
    """None, or {"status": ...} with the queue position and guest if any."""
    booking = work.db.booking(trip_id, member_id)
    if booking is None:
        return None
    result: dict[str, Any] = {"status": booking.status.value}
    if booking.status is Status.WAITING:
        queue = [b.member_id for b in work.db.bookings(trip_id, Status.WAITING)]
        result["position"] = 1 + queue.index(member_id)
    if booking.guests:
        result["guest_name"] = guest_label(booking.guests)
    return result


# --- what members (or organisers for them) do ---------------------------------

def sign_up(work: Work, actor: Member, member: Member, trip: Trip,
            guest_name: str) -> dict[str, Any]:
    """Book a place, or add a guest to an existing booking. Returns status().

    `guest_name` is "" for no guest. Signing up again changes nothing.

    Raises Refused(409) if the trip is cancelled or has started, the guest limit
    is reached, or there is no room to add the guest.
    """
    _check_open(work, trip)
    booking = work.db.booking(trip.id, member.id)
    if booking is None:
        _new_booking(work, actor, member, trip, guest_name)
    elif guest_name and guest_name not in booking.guests:
        _add_guest(work, actor, member, trip, booking, guest_name)
    reminders.send_due(work, trip)
    _refresh_offers(work, trip)
    result = status(work, trip.id, member.id)
    assert result is not None
    return result


def rename_guest(work: Work, actor: Member, member: Member, trip: Trip,
                 new_name: str, old_name: str) -> dict[str, Any]:
    """Swap one guest for another, keeping the places. Returns status().

    `old_name` may be "" when the booking has exactly one guest.

    Raises Refused(409) if the trip is cancelled or has started, there is no
    booking or no such guest, or the new name is already on the booking; and
    Refused(400) if there are several guests and `old_name` is not given.
    """
    _check_open(work, trip)
    booking = work.db.booking(trip.id, member.id)
    if booking is None or not booking.guests:
        raise Refused(409, "There is no guest on this booking to change.")
    if not old_name:
        if len(booking.guests) > 1:
            raise Refused(400, "Say which guest to change with 'replaces'.")
        old_name = booking.guests[0]
    if old_name not in booking.guests:
        raise Refused(409, "There is no guest of that name on this booking.")
    if new_name != old_name:
        if new_name in booking.guests:
            raise Refused(409, "That guest is already on this booking.")
        guests = tuple(new_name if g == old_name else g for g in booking.guests)
        work.db.set_booking_guests(booking.id, guests)
        work.log(actor, Action.GUEST_RENAME, trip.id, member.id,
                 {"from": old_name, "to": new_name})
        notices.rewrite(work, trip, {"guest": _guest_line(guests)}, member.id)
        if actor.id != member.id:
            notices.send(work, MailKind.GUEST_RENAMED, Recipient.of(member),
                         {"guest": _guest_line(guests)}, trip)
    result = status(work, trip.id, member.id)
    assert result is not None
    return result


def drop_out(work: Work, actor: Member, member: Member, trip: Trip,
             guest_only: bool = False) -> None:
    """Give up the booking, or with `guest_only` just the guests.

    Raises Refused(409) if the trip is cancelled or has started, or there is no
    booking (or no guest) to drop.
    """
    _check_open(work, trip)
    booking = work.db.booking(trip.id, member.id)
    if booking is None:
        raise Refused(409, "There is no booking on this trip to drop.")
    if guest_only and not booking.guests:
        raise Refused(409, "There is no guest on this booking.")
    free_before = free_places(work, trip)
    if guest_only:
        _remove_guests(work, actor, trip, booking)
        kind, cause = MailKind.GUEST_REMOVED, f"{member.name}'s guest was removed"
    else:
        _remove_booking(work, actor, trip, booking)
        kind, cause = MailKind.DROPPED_OUT, f"{member.name} dropped out"
    if actor.id != member.id:
        notices.send(work, kind, Recipient.of(member), trip=trip)
    settle(work, trip, free_before, cause)


def accept(work: Work, actor: Member, member: Member, trip: Trip,
           without_guest: bool = False) -> dict[str, Any]:
    """Take a free place from the waiting list (how late places are handed out).

    With `without_guest` the guests are dropped from the booking first, so a
    member can come alone. Accepting when already going changes nothing.
    Returns status().

    Raises Refused(409) if the trip is cancelled or has started, the member is
    not on the waiting list, or there is not room for the whole party.
    """
    _check_open(work, trip)
    booking = work.db.booking(trip.id, member.id)
    if booking is None:
        raise Refused(409, "Only people on the waiting list can accept a place.")
    if booking.status is Status.WAITING:
        free = free_places(work, trip)
        if (1 if without_guest else booking.size) > free:
            raise Refused(409, "Sorry, the place has already been taken." if free <= 0 else
                          "There is not room for both you and your guest. You can accept "
                          "without your guest, or stay on the waiting list.")
        if without_guest and booking.guests:
            booking = _remove_guests(work, actor, trip, booking)
        _give_place(work, trip, booking)
        work.log(actor, Action.ACCEPT, trip.id, member.id)
        if actor.id != member.id:
            notices.send(work, MailKind.ADDED_GOING, Recipient.of(member),
                         {"guest": _guest_line(booking.guests)}, trip)
        reminders.send_due(work, trip)
        _refresh_offers(work, trip)
    result = status(work, trip.id, member.id)
    assert result is not None
    return result


def release_all(work: Work, actor: Member, member: Member) -> None:
    """Take a member being removed off every trip that has not started.

    Raises sqlite3.Error.
    """
    for trip in work.db.booked_trips_after(member.id, work.now):
        booking = work.db.booking(trip.id, member.id)
        assert booking is not None
        free_before = free_places(work, trip)
        _remove_booking(work, actor, trip, booking, {"because": "removed from the club"})
        settle(work, trip, free_before, f"{member.name} was removed from the club")


# --- handing out places -------------------------------------------------------

def settle(work: Work, trip: Trip, free_before: int, cause: str) -> None:
    """Deal with places that may have come free since `free_before` was measured.

    `cause` tells the organisers how a late place came free. Does nothing on a
    cancelled or started trip. Raises sqlite3.Error.
    """
    if trip.cancelled or trip.starts_at <= work.now:
        return
    if not in_late_window(work, trip):
        promote_waiting(work, trip)
        reminders.send_due(work, trip)
        return
    free = free_places(work, trip)
    if free <= max(free_before, 0):
        _refresh_offers(work, trip)
        return
    notices.withdraw(work, trip, notices.OFFERS)
    waiting = work.db.bookings(trip.id, Status.WAITING)
    for booking in waiting:
        _offer(work, trip, booking, free)
    _alert_organisers(work, trip, free, len(waiting), cause)


def promote_waiting(work: Work, trip: Trip) -> None:
    """Outside the late window, give free places to whoever is next and fits.

    Safe to call at any time. Raises sqlite3.Error.
    """
    if trip.cancelled or trip.starts_at <= work.now or in_late_window(work, trip):
        return
    free = free_places(work, trip)
    for booking in work.db.bookings(trip.id, Status.WAITING):
        if booking.size <= free:
            free -= booking.size
            _give_place(work, trip, booking)
            work.log(None, Action.PROMOTE, trip.id, booking.member_id)
            notices.send(work, MailKind.PROMOTED, Recipient.of(_member(work, booking)),
                         {"guest": _guest_line(booking.guests)}, trip)
    _refresh_offers(work, trip)


def _member(work: Work, booking: Booking) -> Member:
    member = work.db.member(booking.member_id)
    if member is None:
        raise sqlite3.DatabaseError(f"booking {booking.id} has no member")
    return member


def _offer_kind(booking: Booking, free: int) -> MailKind:
    return MailKind.PLACE_FREE if booking.size <= free else MailKind.PLACE_FREE_FOR_ONE


def _offer(work: Work, trip: Trip, booking: Booking, free: int) -> None:
    notices.send(work, _offer_kind(booking, free), Recipient.of(_member(work, booking)),
                 {"free": str(free)}, trip)


def _refresh_offers(work: Work, trip: Trip) -> None:
    """Replace unsent offers, and alerts, that the bookings have overtaken."""
    free = free_places(work, trip)
    if free <= 0:
        notices.withdraw(work, trip, {MailKind.ORGANISER_ALERT})
    pending = [mail for mail in work.db.unsent_trip_mail(trip.id) if mail.kind in notices.OFFERS]
    if not pending:
        return
    open_to_offers = free > 0 and in_late_window(work, trip)
    waiting = {b.member_id: b for b in work.db.bookings(trip.id, Status.WAITING)}
    for mail in pending:
        booking = waiting.get(mail.member_id) if mail.member_id is not None else None
        if (booking is not None and open_to_offers and mail.values["free"] == str(free)
                and mail.kind is _offer_kind(booking, free)):
            continue  # still true
        work.db.delete_mail(mail.id)
        if booking is not None and open_to_offers:
            _offer(work, trip, booking, free)


def _alert_organisers(work: Work, trip: Trip, free: int, waiting: int, cause: str) -> None:
    """Late on, a phone call may be needed."""
    note = (f"Everyone waiting ({waiting}) has been emailed, and the first to accept gets it."
            if waiting else
            "Nobody is waiting, so the place will stay empty unless someone is found.")
    recipients = [Recipient.of(member) for member in work.db.contacts(trip.id)]
    for to in recipients or [Recipient(notices.club_contact(work), "organiser")]:
        notices.send(work, MailKind.ORGANISER_ALERT, to,
                     {"free": str(free), "cause": cause, "waiting_note": note}, trip)


# --- changing bookings ----------------------------------------------------------

def _give_place(work: Work, trip: Trip, booking: Booking) -> None:
    work.db.set_booking_status(booking.id, Status.GOING)
    notices.withdraw(work, trip, notices.OFFERS | {MailKind.ADDED_WAITING}, booking.member_id)


def _remove_booking(work: Work, actor: Member, trip: Trip, booking: Booking,
                    detail: dict[str, str] | None = None) -> None:
    work.db.delete_booking(booking.id)
    notices.withdraw(work, trip, notices.BOOKING_NEWS, booking.member_id)
    work.log(actor, Action.DROPOUT, trip.id, booking.member_id,
             {"was": booking.status.value, "guests": booking.guests, **(detail or {})})


def _remove_guests(work: Work, actor: Member, trip: Trip, booking: Booking) -> Booking:
    work.db.set_booking_guests(booking.id, ())
    work.log(actor, Action.GUEST_REMOVE, trip.id, booking.member_id,
             {"guests": booking.guests})
    notices.withdraw(work, trip, {MailKind.GUEST_RENAMED}, booking.member_id)
    notices.rewrite(work, trip, {"guest": ""}, booking.member_id)
    updated = work.db.booking(trip.id, booking.member_id)
    assert updated is not None
    return updated


def _tell_added(work: Work, member: Member, trip: Trip, booking: Booking) -> None:
    """Tell a member what an organiser has booked for them."""
    kind = (MailKind.ADDED_GOING if booking.status is Status.GOING
            else MailKind.ADDED_WAITING)
    notices.send(work, kind, Recipient.of(member),
                 {"guest": _guest_line(booking.guests)}, trip)


def _someone_waiting_fits(work: Work, trip: Trip, free: int) -> bool:
    return any(b.size <= free for b in work.db.bookings(trip.id, Status.WAITING))


def _new_booking(work: Work, actor: Member, member: Member, trip: Trip,
                 guest_name: str) -> None:
    guests = (guest_name,) if guest_name else ()
    if guests and work.config.guests_per_member < 1:
        raise Refused(409, "Guests cannot be brought at the moment.")
    free = free_places(work, trip)
    size = 1 + len(guests)
    # Late on, a free place belongs to the waiting list if anyone on it can use it.
    reserved = in_late_window(work, trip) and _someone_waiting_fits(work, trip, free)
    place = Status.GOING if size <= free and not reserved else Status.WAITING
    work.db.insert_booking(trip.id, member.id, place, guests)
    booking = work.db.booking(trip.id, member.id)
    assert booking is not None
    notices.withdraw(work, trip, {MailKind.DROPPED_OUT}, member.id)
    work.log(actor, Action.SIGNUP, trip.id, member.id,
             {"status": place.value, "guests": guests})
    if actor.id != member.id:
        _tell_added(work, member, trip, booking)
    if reserved and size <= free:
        _offer(work, trip, booking, free)


def _add_guest(work: Work, actor: Member, member: Member, trip: Trip, booking: Booking,
               guest_name: str) -> None:
    limit = work.config.guests_per_member
    if len(booking.guests) >= limit:
        raise Refused(409, f"Each member may bring {limit} guest{'' if limit == 1 else 's'} "
                           "per trip. To swap one for someone else, change the guest's name.")
    free = free_places(work, trip)
    if booking.status is Status.GOING:
        no_room = free < 1 or (in_late_window(work, trip)
                               and _someone_waiting_fits(work, trip, free))
    else:
        no_room = free < booking.size + 1
    if no_room:
        raise Refused(409, "There is no room for a guest on this trip. "
                           "Your booking has not changed.")
    work.db.set_booking_guests(booking.id, (*booking.guests, guest_name))
    updated = work.db.booking(trip.id, member.id)
    assert updated is not None
    work.log(actor, Action.GUEST_ADD, trip.id, member.id, {"guests": [guest_name]})
    notices.withdraw(work, trip, {MailKind.GUEST_REMOVED}, member.id)
    notices.rewrite(work, trip, {"guest": _guest_line(updated.guests)}, member.id)
    if actor.id != member.id:
        _tell_added(work, member, trip, updated)
    promote_waiting(work, trip)


def _check_open(work: Work, trip: Trip) -> None:
    if trip.cancelled:
        raise Refused(409, "This trip has been cancelled.")
    if trip.starts_at <= work.now:
        raise Refused(409, "This trip has already started.")

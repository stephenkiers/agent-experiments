"""Places and waiting lists: the rules for who is going.

Every function here must be called inside a transaction (`conn`). Besides the
Refused errors listed, each can raise ClockError, OSError and sqlite3.Error, and
the transaction must then be rolled back.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import timedelta
from typing import List, Optional, Tuple

from .context import Club, get_member, get_trip
from .errors import Refused
from .models import (
    Booking,
    BookingRequest,
    BookingStatus,
    Entry,
    Json,
    LogAction,
    MailKind,
    Member,
    Trip,
)
from .notes import guest_note, on_behalf_note
from .store import bookings as store
from .store import trips as trip_store


@dataclass(frozen=True)
class _Outcome:
    """What a sign-up changed, so it can be logged and announced."""

    mail: MailKind
    action: LogAction
    guests: Tuple[str, ...]


def booking_summary(conn: sqlite3.Connection, trip_id: int, member_id: int) -> Optional[Json]:
    """The member's status, queue position and guest on a trip; None if not booked."""
    booking = store.live(conn, trip_id, member_id)
    if booking is None:
        return None
    result: Json = {"status": booking.status.value}
    if booking.status == BookingStatus.WAITING:
        queue = [entry.member.id for entry in
                 store.entries_with_status(conn, trip_id, BookingStatus.WAITING)]
        result["position"] = queue.index(member_id) + 1
    if booking.guests:
        result["guest_name"] = ", ".join(booking.guests)
    return result


def is_open(club: Club, trip: Trip) -> bool:
    """Neither cancelled nor started."""
    return not trip.cancelled and trip.starts_at > club.now()


def require_open(club: Club, trip: Trip) -> None:
    """Raises Refused (409) if the trip is cancelled or has started."""
    if trip.cancelled:
        raise Refused(409, "This trip has been cancelled.")
    if not is_open(club, trip):
        raise Refused(409, "This trip has already started.")


def hand_out_free_places(club: Club, conn: sqlite3.Connection, trip_id: int,
                         freed: bool = False) -> None:
    """Call after anything that could let someone move up. Raises Refused (404).

    Normally the first people waiting who fit are moved up automatically. In the
    last hours before a trip nobody is moved; instead, when places have just been
    `freed`, everyone waiting is told and the first to accept gets one.
    """
    trip = get_trip(conn, trip_id)
    if not is_open(club, trip):
        return
    late = _in_late_window(club, trip)
    while True:
        free = _free_places(conn, trip)
        waiting = store.entries_with_status(conn, trip_id, BookingStatus.WAITING)
        if free <= 0 or not waiting:
            return
        if late:
            break
        # A party too big for the space keeps its turn but is passed over for now.
        entry = next((entry for entry in waiting if entry.booking.party_size <= free), None)
        if entry is None:
            return
        _move_up(club, conn, trip, entry)
    if freed:
        for entry in waiting:
            _offer(club, conn, trip, entry.member, free)


def signup(club: Club, conn: sqlite3.Connection, actor: Member, trip_id: int,
           request: BookingRequest) -> Json:
    """Sign up, join the waiting list, or add a guest. Returns status (and position).

    Raises Refused: 404 no such trip or member; 403 acting for someone else or
    going over the limit without being an organiser; 409 trip closed, too many
    guests or no room for them.
    """
    trip = get_trip(conn, trip_id)
    member, on_behalf = _target_member(conn, actor, request.member_id)
    if request.over_limit and not actor.organiser:
        raise Refused(403, "Only an organiser can go over the limit.")
    require_open(club, trip)
    hand_out_free_places(club, conn, trip_id)
    booking = store.live(conn, trip_id, member.id)
    guests = _guests_after(club, booking, request.guest_name)
    if booking is None:
        outcome = _create_booking(club, conn, trip, member, guests, request.over_limit)
    else:
        amended = _amend_booking(conn, trip, booking, guests, request.over_limit)
        if amended is None:
            return _status_reply(conn, trip_id, member.id)
        outcome = amended
    _announce_signup(club, conn, actor, trip, member, outcome, on_behalf, request.over_limit)
    return _status_reply(conn, trip_id, member.id)


def dropout(club: Club, conn: sqlite3.Connection, actor: Member, trip_id: int,
            request: BookingRequest) -> None:
    """Give up a booking, or with `guest_only` just the guest.

    Raises Refused: 404 no such trip or member; 403 acting for someone else
    without being an organiser; 409 trip closed or nothing to drop.
    """
    trip = get_trip(conn, trip_id)
    member, on_behalf = _target_member(conn, actor, request.member_id)
    require_open(club, trip)
    booking = store.live(conn, trip_id, member.id)
    if booking is None:
        raise Refused(409, "There is no sign-up for this trip to drop.")
    if request.guest_only:
        if not booking.guests:
            raise Refused(409, "There is no guest on this booking.")
        store.set_guests(conn, booking, ())
        kind, action = MailKind.GUEST_REMOVED, LogAction.GUEST_REMOVED
    else:
        store.set_status(conn, booking, BookingStatus.OUT)
        kind, action = MailKind.DROPPED_OUT, LogAction.DROPPED_OUT
    club.record(conn, actor, action, trip_id, member.id, {"was": booking.status.value})
    club.trip_mail(conn, kind, member, trip, guest=guest_note(kind, booking.guests),
                   by_organiser=on_behalf_note(on_behalf))
    had_place = booking.status == BookingStatus.GOING
    hand_out_free_places(club, conn, trip_id, freed=had_place)
    if had_place and _in_late_window(club, trip):
        _alert_contacts(club, conn, trip, member, request.guest_only)


def accept(club: Club, conn: sqlite3.Connection, actor: Member, trip_id: int,
           request: BookingRequest) -> Json:
    """Take a free place from the waiting list (used in the late window).

    Raises Refused: 404 no such trip or member; 403 acting for someone else
    without being an organiser; 409 trip closed, not waiting, or no room left.
    """
    trip = get_trip(conn, trip_id)
    member, on_behalf = _target_member(conn, actor, request.member_id)
    require_open(club, trip)
    booking = store.live(conn, trip_id, member.id)
    if booking is None:
        raise Refused(409, "You are not on the waiting list for this trip.")
    if booking.status == BookingStatus.WAITING:
        if booking.party_size > _free_places(conn, trip):
            raise Refused(409, "Sorry, there is no free place for you (and any guest) any more.")
        store.set_status(conn, booking, BookingStatus.GOING)
        club.record(conn, actor, LogAction.ACCEPTED, trip_id, member.id)
        club.trip_mail(conn, MailKind.SIGNED_UP, member, trip,
                       guest=guest_note(MailKind.SIGNED_UP, booking.guests),
                       by_organiser=on_behalf_note(on_behalf))
    return _status_reply(conn, trip_id, member.id)


def release_member(club: Club, conn: sqlite3.Connection, actor: Member, member_id: int) -> None:
    """Free a departing member's places on trips that have not started. No email to them."""
    for booking in store.trips_to_leave(conn, member_id, club.now()):
        store.set_status(conn, booking, BookingStatus.OUT)
        club.record(conn, actor, LogAction.DROPPED_OUT, booking.trip_id, member_id,
                    {"was": booking.status.value, "reason": "removed from the club"})
        hand_out_free_places(club, conn, booking.trip_id,
                             freed=booking.status == BookingStatus.GOING)


def _guests_after(club: Club, booking: Optional[Booking], new_name: str) -> Tuple[str, ...]:
    current = booking.guests if booking else ()
    if not new_name or new_name.casefold() in (g.casefold() for g in current):
        return current
    limit = club.settings().guests_per_member
    if len(current) >= limit:
        raise Refused(409, f"You can bring at most {limit} guest(s) on a trip.")
    return current + (new_name,)


def _create_booking(club: Club, conn: sqlite3.Connection, trip: Trip, member: Member,
                    guests: Tuple[str, ...], over_limit: bool) -> _Outcome:
    size = 1 + len(guests)
    if size > trip.places and not over_limit:
        raise Refused(409, "The trip does not have enough places for you and your guest.")
    free = _free_places(conn, trip)
    waiting = store.entries_with_status(conn, trip.id, BookingStatus.WAITING)
    # At short notice a free place belongs to those already waiting who could use it.
    spoken_for = (_in_late_window(club, trip)
                  and any(entry.booking.party_size <= free for entry in waiting))
    goes = over_limit or (size <= free and not spoken_for)
    status = BookingStatus.GOING if goes else BookingStatus.WAITING
    store.join(conn, trip.id, member.id, status, guests)
    return _Outcome(MailKind.SIGNED_UP if goes else MailKind.WAITING, LogAction.SIGNED_UP, guests)


def _amend_booking(conn: sqlite3.Connection, trip: Trip, booking: Booking,
                   guests: Tuple[str, ...], over_limit: bool) -> Optional[_Outcome]:
    """Add a guest or force a waiting member in. None if there is nothing to change."""
    added = guests != booking.guests
    size = 1 + len(guests)
    needed = size - booking.party_size if booking.status == BookingStatus.GOING else size
    if added and needed > _free_places(conn, trip) and not over_limit:
        raise Refused(409, "There is no room for your guest. Your booking has not changed.")
    forced = over_limit and booking.status == BookingStatus.WAITING
    if not added and not forced:
        return None
    store.set_guests(conn, booking, guests)
    if forced:
        store.set_status(conn, booking, BookingStatus.GOING)
        return _Outcome(MailKind.SIGNED_UP, LogAction.SIGNED_UP, guests)
    waiting = booking.status == BookingStatus.WAITING
    return _Outcome(MailKind.WAITING if waiting else MailKind.GUEST_ADDED,
                    LogAction.GUEST_ADDED, guests)


def _announce_signup(club: Club, conn: sqlite3.Connection, actor: Member, trip: Trip,
                     member: Member, outcome: _Outcome, on_behalf: bool, over_limit: bool) -> None:
    booking = store.live(conn, trip.id, member.id)
    assert booking is not None  # it was just written in this transaction
    details: Json = {"result": booking.status.value}
    if outcome.guests:
        details["guests"] = list(outcome.guests)
    if over_limit:
        details["over_limit"] = True
    club.record(conn, actor, outcome.action, trip.id, member.id, details)
    club.trip_mail(conn, outcome.mail, member, trip,
                   guest=guest_note(outcome.mail, outcome.guests),
                   by_organiser=on_behalf_note(on_behalf))
    free = _free_places(conn, trip)
    if (booking.status == BookingStatus.WAITING and _in_late_window(club, trip)
            and booking.party_size <= free):
        _offer(club, conn, trip, member, free)


def _target_member(conn: sqlite3.Connection, actor: Member,
                   member_id: Optional[int]) -> Tuple[Member, bool]:
    """The member being booked, and whether that is someone other than the caller."""
    if member_id is None or member_id == actor.id:
        return actor, False
    if not actor.organiser:
        raise Refused(403, "Only an organiser can do that for someone else.")
    return get_member(conn, member_id), True


def _in_late_window(club: Club, trip: Trip) -> bool:
    window = timedelta(hours=club.settings().late_window_hours)
    return trip.starts_at - club.now() <= window


def _free_places(conn: sqlite3.Connection, trip: Trip) -> int:
    """Negative when a trip is over-full."""
    return trip.places - store.places_taken(conn, trip.id)


def _move_up(club: Club, conn: sqlite3.Connection, trip: Trip, entry: Entry) -> None:
    store.set_status(conn, entry.booking, BookingStatus.GOING)
    club.record(conn, None, LogAction.MOVED_UP, trip.id, entry.member.id)
    club.trip_mail(conn, MailKind.PROMOTED, entry.member, trip,
                   guest=guest_note(MailKind.PROMOTED, entry.booking.guests))


def _status_reply(conn: sqlite3.Connection, trip_id: int, member_id: int) -> Json:
    result = booking_summary(conn, trip_id, member_id)
    assert result is not None  # callers only ask about a live booking
    result.pop("guest_name", None)
    return result


def _offer(club: Club, conn: sqlite3.Connection, trip: Trip, member: Member, free: int) -> None:
    news = f"Places free just now: {free}. You need one for yourself and one for any guest."
    club.trip_mail(conn, MailKind.PLACE_FREE, member, trip, news=news)


def _alert_contacts(club: Club, conn: sqlite3.Connection, trip: Trip, member: Member,
                    guest_only: bool) -> None:
    """Tell the organisers about a late drop-out, in case someone needs a phone call."""
    what = "removed their guest from" if guest_only else "dropped out of"
    news = f"{member.name} has {what} this trip at short notice."
    waiting: List[Entry] = store.entries_with_status(conn, trip.id, BookingStatus.WAITING)
    if _free_places(conn, trip) > 0 and waiting:
        news += (" The waiting list has been emailed about the free place; you may want to phone"
                 " anyone there who does not read email.")
    for organiser in trip_store.contacts(conn, trip.id):
        club.trip_mail(conn, MailKind.ORGANISER_ALERT, organiser, trip, news=news)

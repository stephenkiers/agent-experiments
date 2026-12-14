"""Places and the waiting list.

Rules:
- A booking is one member, optionally with a guest; it needs 1 or 2 places and
  both are either going or waiting.
- The waiting list is first come, first served. Someone who doesn't fit (a pair
  and one free place) is passed over but keeps their position.
- Outside the late window a freed place is given out at once. Inside it, everyone
  waiting is told and the first to accept gets it.
- Nobody is ever removed because a trip has more people than places.

Every function runs in the caller's transaction and may raise sqlite3.Error, plus
the Refused statuses given.
"""

from __future__ import annotations

from typing import List, Optional

from . import history, limits, lookups, mail, notify
from .context import Work
from .errors import bad_request, conflict, forbidden
from .models import (
    Action,
    Attendee,
    Booking,
    Json,
    MailKind,
    Member,
    Recipient,
    Status,
    Trip,
    places_needed,
)
from .requests import AcceptRequest, DropoutRequest, SignupRequest
from .store import Store


def places_taken(store: Store, trip_id: int) -> int:
    """Places held by those going, guests included. Runs in the caller's transaction. Raises sqlite3.Error."""
    return sum(a.booking.places for a in store.attendees(trip_id, Status.GOING))


def free_places(store: Store, trip: Trip) -> int:
    """Negative when the trip is over-full."""
    return trip.places - places_taken(store, trip.id)


def waiting(store: Store, trip_id: int) -> List[Attendee]:
    """The waiting list, first in line first."""
    return store.attendees(trip_id, Status.WAITING)


def position(store: Store, booking: Booking) -> int:
    """Place in the queue, from 1. `booking` must be waiting."""
    return [a.booking.id for a in waiting(store, booking.trip_id)].index(booking.id) + 1


def status_reply(store: Store, booking: Booking) -> Json:
    """The reply for a saved booking. Runs in the caller's transaction. Raises sqlite3.Error."""
    if booking.status is Status.GOING:
        return {"status": Status.GOING.value}
    return {"status": Status.WAITING.value, "position": position(store, booking)}


def in_late_window(work: Work, trip: Trip) -> bool:
    """Whether freed places must now be accepted. Pure; cannot fail for valid input."""
    return work.now >= trip.starts_at - work.config.late_window_hours * limits.SECONDS_PER_HOUR


def check_open(work: Work, trip: Trip) -> None:
    """Raises Refused 409 if the trip is cancelled or has started."""
    if trip.cancelled:
        raise conflict("This trip has been cancelled.")
    if work.now >= trip.starts_at:
        raise conflict("This trip has already started.")


def _subject(work: Work, actor: Member, member_id: Optional[int]) -> Member:
    """The member being acted for. Raises Refused 403 (not an organiser) or 404."""
    if member_id is None or member_id == actor.id:
        return actor
    if not actor.organiser:
        raise forbidden("Only organisers can act for someone else.")
    return lookups.member(work.store, member_id)


def _current(work: Work, trip: Trip, member: Member) -> Booking:
    booking = work.store.booking(trip.id, member.id)
    assert booking is not None, "the caller has just saved or checked this booking"
    return booking


def _someone_waiting_fits(store: Store, trip: Trip, free: int) -> bool:
    return any(a.booking.places <= free for a in waiting(store, trip.id))


def sign_up(work: Work, actor: Member, trip_id: int, request: SignupRequest) -> Booking:
    """Sign a member up, or change the guest on their existing booking.

    Raises Refused 400 (guests switched off), 403 (not an organiser, but acting for
    someone else or going over the limit), 404 (no such trip or member) or 409
    (trip closed, or no room to add a guest).
    """
    trip = lookups.trip(work.store, trip_id)
    member = _subject(work, actor, request.member_id)
    if request.guest_name is not None and not work.config.guests_per_member:
        raise bad_request("Guests can't be booked at the moment.")
    if request.over_limit and not actor.organiser:
        raise forbidden("Only organisers can go over the limit.")
    check_open(work, trip)
    booking = work.store.booking(trip.id, member.id)
    if booking is None:
        return _create_booking(work, actor, trip, member, request)
    return _change_booking(work, actor, trip, member, booking, request)


def _create_booking(work: Work, actor: Member, trip: Trip, member: Member,
                    request: SignupRequest) -> Booking:
    need = places_needed(request.guest_name)
    free = free_places(work.store, trip)
    # A free place belongs to people already waiting who could use it.
    fits = need <= free and not _someone_waiting_fits(work.store, trip, free)
    status = Status.GOING if fits or request.over_limit else Status.WAITING
    work.store.add_booking(trip.id, member.id, status, request.guest_name)
    booking = _current(work, trip, member)
    action = Action.SIGNED_UP if status is Status.GOING else Action.JOINED_WAITING
    history.record(work, actor, action, trip.id, member.id, _details(request))
    if actor.id != member.id:
        _tell_signed_up(work, trip, member, booking)
    elif status is Status.WAITING and need <= free and in_late_window(work, trip):
        notify.tell(work, MailKind.PLACE_FREE, Recipient.of(member), trip,
                    {"free": str(free), "pair_line": ""})
    return booking


def _change_booking(work: Work, actor: Member, trip: Trip, member: Member, booking: Booking,
                    request: SignupRequest) -> Booking:
    changed = False
    guest = request.guest_name
    if guest and guest != booking.guest_name:
        if not booking.guest_name and not request.over_limit:
            _check_room_for_guest(work, trip, booking, guest)
        work.store.set_guest(booking.id, guest)
        history.record(work, actor, Action.SET_GUEST, trip.id, member.id, _details(request))
        changed = True
    if request.over_limit and booking.status is Status.WAITING:
        work.store.set_status(booking.id, Status.GOING)
        history.record(work, actor, Action.GIVEN_PLACE, trip.id, member.id, "over the limit")
        changed = True
    booking = _current(work, trip, member)
    if changed and actor.id != member.id:
        _tell_signed_up(work, trip, member, booking)
    return booking


def _check_room_for_guest(work: Work, trip: Trip, booking: Booking, guest: str) -> None:
    """Whether a guest may join this booking. Raises Refused 409."""
    free = free_places(work.store, trip)
    if booking.status is Status.GOING:
        room = free >= 1 and not _someone_waiting_fits(work.store, trip, free)
    else:
        room = free >= places_needed(guest)  # both would wait, so there must be room for both
    if not room:
        raise conflict("There isn't room to add a guest. Your booking is unchanged.")


def _details(request: SignupRequest) -> str:
    parts = [f"guest: {request.guest_name}"] if request.guest_name else []
    if request.over_limit:
        parts.append("organiser allowed over the limit")
    return ", ".join(parts)


def _tell_signed_up(work: Work, trip: Trip, member: Member, booking: Booking) -> None:
    values = {"guest_line": f"Your guest {booking.guest_name} is included.\n" if booking.guest_name else ""}
    kind = MailKind.SIGNED_UP_FOR_YOU
    if booking.status is Status.WAITING:
        kind = MailKind.WAITING_FOR_YOU
        values["position"] = str(position(work.store, booking))
    notify.tell(work, kind, Recipient.of(member), trip, values)


def drop_out(work: Work, actor: Member, trip_id: int, request: DropoutRequest) -> None:
    """Take a member (or just their guest) off a trip or its waiting list.

    Raises Refused 403, 404, or 409 (trip closed, not signed up, or no guest).
    """
    trip = lookups.trip(work.store, trip_id)
    member = _subject(work, actor, request.member_id)
    check_open(work, trip)
    booking = work.store.booking(trip.id, member.id)
    if booking is None:
        raise conflict("Not signed up for this trip.")
    if request.guest_only and not booking.guest_name:
        raise conflict("There is no guest on this booking.")
    free_before = free_places(work.store, trip)
    if request.guest_only:
        _remove_guest(work, actor, trip, member, booking)
    else:
        _remove_booking(work, actor, trip, member, booking)
    rebalance(work, trip, free_before)


def _remove_guest(work: Work, actor: Member, trip: Trip, member: Member, booking: Booking) -> None:
    guest = booking.guest_name or ""
    work.store.set_guest(booking.id, None)
    history.record(work, actor, Action.REMOVED_GUEST, trip.id, member.id, guest)
    if actor.id != member.id:
        notify.tell(work, MailKind.GUEST_REMOVED_FOR_YOU, Recipient.of(member), trip, {"guest_name": guest})


def _remove_booking(work: Work, actor: Member, trip: Trip, member: Member, booking: Booking) -> None:
    work.store.delete_booking(trip.id, member.id)
    action = Action.DROPPED_OUT if booking.status is Status.GOING else Action.LEFT_WAITING
    history.record(work, actor, action, trip.id, member.id)
    mail.withdraw(work.store, trip_id=trip.id, member_id=member.id, kind=MailKind.REMINDER)
    if actor.id != member.id:
        notify.tell(work, MailKind.DROPPED_OUT_FOR_YOU, Recipient.of(member), trip)


def accept(work: Work, actor: Member, trip_id: int, request: AcceptRequest) -> Booking:
    """Take a free place from the waiting list. Accepting twice is harmless.

    Raises Refused 403, 404, or 409 (trip closed, not waiting, or no room left).
    """
    trip = lookups.trip(work.store, trip_id)
    member = _subject(work, actor, request.member_id)
    check_open(work, trip)
    booking = work.store.booking(trip.id, member.id)
    if booking is None:
        raise conflict("Not on the waiting list for this trip.")
    if booking.status is Status.GOING:
        return booking
    if booking.places > free_places(work.store, trip):
        raise conflict("Sorry, there is no free place left for this booking.")
    work.store.set_status(booking.id, Status.GOING)
    history.record(work, actor, Action.ACCEPTED, trip.id, member.id)
    booking = _current(work, trip, member)
    if actor.id != member.id:
        _tell_signed_up(work, trip, member, booking)
    return booking


def rebalance(work: Work, trip: Trip, free_before: int) -> None:
    """Call after anything that may have freed places or moved the trip, passing the
    number of free places there were beforehand."""
    if trip.cancelled or work.now >= trip.starts_at:
        return
    free = free_places(work.store, trip)
    queue = waiting(work.store, trip.id)
    if not queue or free <= 0:
        return
    if not in_late_window(work, trip):
        _promote_waiting(work, trip, queue, free)
    elif free > free_before:  # otherwise there is nothing new to tell anyone
        _offer_free_places(work, trip, queue, free)


def _promote_waiting(work: Work, trip: Trip, queue: List[Attendee], free: int) -> None:
    for attendee in queue:
        booking = attendee.booking
        if booking.places <= free:
            work.store.set_status(booking.id, Status.GOING)
            free -= booking.places
            history.record(work, None, Action.PROMOTED, trip.id, booking.member_id)
            notify.tell(work, MailKind.PROMOTED, Recipient.of(attendee.member), trip)


def _offer_free_places(work: Work, trip: Trip, queue: List[Attendee], free: int) -> None:
    for attendee in queue:
        pair_line = ""
        if attendee.booking.places > free:
            pair_line = ("There is not room for you and your guest at the moment. "
                         "To take a place on your own, remove your guest first.\n")
        notify.tell(work, MailKind.PLACE_FREE, Recipient.of(attendee.member), trip,
                    {"free": str(free), "pair_line": pair_line})
    names = "\n".join(f"{number}. {a.member.name}" for number, a in enumerate(queue, 1))
    notify.tell_contacts(work, MailKind.PLACE_FREE_ORGANISERS, trip, {"free": str(free), "waiting": names})

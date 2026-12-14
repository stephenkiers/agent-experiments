"""Places and the waiting list: who gets a place, and when.

The rules, in one place:

* A member and their guests are a "party". They go, or wait, together.
* The waiting list is first come, first served. A party too big for the free
  places is passed over but keeps its position.
* Until late_window_hours before the start, freed places are given out
  automatically. After that, the parties that fit are told and the first to
  accept gets it.
* While someone waiting could use a free place, nobody else can take it.
* Nothing changes once a trip has started or been cancelled.
* Nobody is ever taken off a trip because it became over-full.

All functions run inside the caller's transaction and can raise sqlite3.Error.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, replace

from . import notices
from .context import Context
from .errors import Conflict, NotAllowed
from .inputs import Accept, DropOut, SignUp
from .limits import MAX_ID
from .models import Action, Booking, BookingStatus, MailKind, Member, Trip

GOING, WAITING = BookingStatus.GOING, BookingStatus.WAITING


def has_started(ctx: Context, trip: Trip) -> bool:
    return ctx.now >= trip.starts_at


def in_late_window(ctx: Context, trip: Trip) -> bool:
    return ctx.now >= trip.starts_at - dt.timedelta(hours=ctx.config.late_window_hours)


def places_taken(ctx: Context, trip_id: int) -> int:
    """Members and guests going."""
    return sum(b.party_size for b in ctx.store.bookings(trip_id, GOING))


def free_places(ctx: Context, trip: Trip) -> int:
    """Negative if the trip is over-full."""
    return trip.places - places_taken(ctx, trip.id)


def position(ctx: Context, booking: Booking) -> int | None:
    """Place in the queue, from 1; None for someone who is going."""
    if booking.status == GOING:
        return None
    queue = [b.id for b in ctx.store.bookings(booking.trip_id, WAITING)]
    return queue.index(booking.id) + 1


def status_reply(ctx: Context, booking: Booking) -> dict[str, object]:
    """The booking as the API reports it. It must still be in the database."""
    if booking.status == GOING:
        return {"status": GOING.value}
    return {"status": WAITING.value, "position": position(ctx, booking)}


def ensure_open(ctx: Context, trip: Trip) -> None:
    """Raises Conflict if the trip has been cancelled or has started."""
    if trip.cancelled:
        raise Conflict("This trip has been cancelled.")
    if has_started(ctx, trip):
        raise Conflict("This trip has already started.")


def booking_member(ctx: Context, actor: Member, member_id: int | None) -> Member:
    """Whose booking a request is about. Organisers may name someone else.

    Raises NotAllowed if a member names another, NotFound if there is no
    such current member.
    """
    if member_id is None or member_id == actor.id:
        return actor
    if not actor.organiser:
        raise NotAllowed("Only an organiser can do that for someone else.")
    return ctx.current_member(member_id)


def _someone_waiting_fits(ctx: Context, trip: Trip, free: int) -> bool:
    return any(b.party_size <= free for b in ctx.store.bookings(trip.id, WAITING))


def _offer(ctx: Context, trip: Trip, member: Member, booking: Booking) -> None:
    """Tell someone waiting that a late place is there to be accepted."""
    ctx.store.delete_trip_mail(trip.id, [MailKind.OFFER], member.id)
    notices.queue(ctx, MailKind.OFFER, member, trip, party=str(booking.party_size),
                  free=str(free_places(ctx, trip)))


def _offer_if_fits(ctx: Context, trip: Trip, member: Member, booking: Booking) -> None:
    if (booking.status == WAITING and in_late_window(ctx, trip)
            and booking.party_size <= free_places(ctx, trip)):
        _offer(ctx, trip, member, booking)


def _give_place(ctx: Context, actor: Member | None, trip: Trip, booking: Booking,
                action: Action, kind: MailKind) -> None:
    """Move a waiting party on to the trip."""
    ctx.store.update_booking(booking.id, GOING, booking.guests)
    ctx.record(actor, action, trip.id, booking.member_id)
    notices.withdraw_booking_mail(ctx, trip.id, booking.member_id)
    line = notices.guest_line(booking.guests)
    notices.queue(ctx, kind, ctx.holder(booking), trip, guest_line=line)


def settle(ctx: Context, trip: Trip, free_before: int, reoffer: bool = False) -> None:
    """Deal with places that may have come free. Call after any such change.

    `reoffer` repeats late offers, for when earlier ones no longer hold.
    """
    if trip.cancelled or has_started(ctx, trip):
        return
    free = free_places(ctx, trip)
    queue = ctx.store.bookings(trip.id, WAITING)
    if not in_late_window(ctx, trip):
        for booking in queue:
            if booking.party_size <= free:
                free -= booking.party_size
                _give_place(ctx, None, trip, booking, Action.PROMOTED, MailKind.PROMOTED)
        return
    for booking in queue:  # withdraw offers that can no longer be taken up
        if booking.party_size > free:
            ctx.store.delete_trip_mail(trip.id, [MailKind.OFFER], booking.member_id)
    freed = free > max(free_before, 0)
    if free > 0 and (freed or reoffer):
        names = []
        for booking in queue:
            member = ctx.holder(booking)
            names.append(member.name)
            if booking.party_size <= free:
                _offer(ctx, trip, member, booking)
        if freed:
            notices.late_place(ctx, trip, free, names)


# ---- signing up


@dataclass(frozen=True)
class Change:
    """What a sign-up request did, for the log and the email."""

    booking: Booking
    action: Action
    mail: MailKind
    detail: dict[str, object]


def sign_up(ctx: Context, actor: Member, trip: Trip, request: SignUp) -> dict[str, object]:
    """Join a trip, or add, replace or restore on a booking.

    The trip must be open. Returns the booking's status. Asking for what is
    already booked changes nothing.

    Raises Conflict (trip closed, guest limit, no room, nothing to replace or
    restore), NotAllowed (an organiser-only request) or NotFound.
    """
    ensure_open(ctx, trip)
    member = booking_member(ctx, actor, request.member_id)
    if (request.over_limit or request.restore) and not actor.organiser:
        raise NotAllowed("Only an organiser can do that.")
    booking = ctx.store.booking(trip.id, member.id)
    change: Change | None
    if request.restore:
        change = restore_booking(ctx, trip, member, booking, request.over_limit)
    elif booking is None:
        if request.replace_guest:
            raise Conflict("There is no booking with a guest to replace.")
        change = create_booking(ctx, actor, trip, member, request)
    else:
        change = change_booking(ctx, trip, booking, request)
    if change:
        notify_booking(ctx, actor, trip, member, change)
    current = ctx.store.booking(trip.id, member.id)
    assert current is not None
    return status_reply(ctx, current)


def _check_guest_limit(ctx: Context, count: int) -> None:
    allowed = ctx.config.guests_per_member
    if count > allowed:
        raise Conflict(f"A member may bring at most {allowed} guest(s) on a trip. "
                       "To change who is coming, send replace_guest.")


def create_booking(ctx: Context, actor: Member, trip: Trip, member: Member,
                   request: SignUp) -> Change:
    """A new party goes if there is room, and otherwise joins the queue."""
    guests = () if request.guest_name is None else (request.guest_name,)
    _check_guest_limit(ctx, len(guests))
    free = free_places(ctx, trip)
    has_room = 1 + len(guests) <= free and not _someone_waiting_fits(ctx, trip, free)
    status = GOING if request.over_limit or has_room else WAITING
    booking = ctx.store.add_booking(trip.id, member.id, status, guests)
    return Change(booking, Action.SIGNED_UP, _joined_mail(actor, member, status),
                  {"over_limit": request.over_limit})


def _joined_mail(actor: Member, member: Member, status: BookingStatus) -> MailKind:
    if actor.id == member.id:
        return MailKind.GOING if status == GOING else MailKind.WAITING
    return MailKind.ADDED_GOING if status == GOING else MailKind.ADDED_WAITING


def change_booking(ctx: Context, trip: Trip, booking: Booking,
                   request: SignUp) -> Change | None:
    """Add or replace a guest, or let an organiser give a waiting party a
    place over the limit. Returns None if there is nothing to do."""
    if request.replace_guest:
        return _replace_guest(ctx, booking, request)
    new_guest = request.guest_name is not None and request.guest_name not in booking.guests
    upgrade = request.over_limit and booking.status == WAITING
    if not new_guest and not upgrade:
        return None
    guests = booking.guests
    if new_guest:
        assert request.guest_name is not None
        guests = (*guests, request.guest_name)
        _check_guest_limit(ctx, len(guests))
        if not request.over_limit:
            _check_room_for_guest(ctx, trip, booking)
    status = GOING if upgrade else booking.status
    ctx.store.update_booking(booking.id, status, guests)
    return Change(replace(booking, status=status, guests=guests), Action.CHANGED_BOOKING,
                  MailKind.BOOKING_CHANGED, {"over_limit": request.over_limit})


def _check_room_for_guest(ctx: Context, trip: Trip, booking: Booking) -> None:
    """A party already going needs one more place, which nobody waiting could
    use; a party still waiting needs room for everyone."""
    free = free_places(ctx, trip)
    if booking.status == GOING:
        room = free >= 1 and not _someone_waiting_fits(ctx, trip, free)
    else:
        room = free >= booking.party_size + 1
    if not room:
        raise Conflict("There is no room for a guest on this trip. "
                       "Your booking has not changed.")


def _replace_guest(ctx: Context, booking: Booking, request: SignUp) -> Change | None:
    """Swap or correct a guest's name; the party keeps its place."""
    new, old = request.guest_name, request.old_guest_name
    assert new is not None
    if old is None:
        if len(booking.guests) != 1:
            raise Conflict("Say which guest to replace, in old_guest_name."
                           if booking.guests else "There is no guest on this booking.")
        old = booking.guests[0]
    if old not in booking.guests:
        raise Conflict("There is no guest of that name on this booking.")
    if old == new:
        return None
    guests = tuple(new if name == old else name for name in booking.guests)
    ctx.store.update_booking(booking.id, booking.status, guests)
    return Change(replace(booking, guests=guests), Action.REPLACED_GUEST,
                  MailKind.BOOKING_CHANGED, {"was": old})


def restore_booking(ctx: Context, trip: Trip, member: Member, existing: Booking | None,
                    over_limit: bool) -> Change:
    """Put back what a member lost when they were removed, with their old
    place in the queue. A lost place is returned if there is room (or with
    over_limit); otherwise they wait at their old position."""
    lost = None if existing else _lost_booking(ctx, trip.id, member.id)
    if lost is None:
        raise Conflict("There is no removed booking to restore for this member.")
    was, guests, queue_number = lost
    fits = 1 + len(guests) <= free_places(ctx, trip)
    status = GOING if was == GOING and (fits or over_limit) else WAITING
    booking = ctx.store.add_booking(trip.id, member.id, status, guests, queue_number)
    mail = MailKind.ADDED_GOING if status == GOING else MailKind.ADDED_WAITING
    return Change(booking, Action.RESTORED, mail, {"over_limit": over_limit})


def _lost_booking(ctx: Context, trip_id: int,
                  member_id: int) -> tuple[BookingStatus, tuple[str, ...], int] | None:
    """The status, guests and queue number recorded at removal, if that was
    the last thing to happen to this member's booking."""
    entries = ctx.store.log_entries(1, MAX_ID, trip_id, member_id)
    if not entries or entries[0].action != Action.DROPPED_OUT:
        return None
    detail = entries[0].detail
    guests, number = detail.get("guests"), detail.get("queue_number")
    if not detail.get("member_removed") or not isinstance(guests, list) \
            or not isinstance(number, int):
        return None
    return BookingStatus(str(detail.get("was"))), tuple(str(g) for g in guests), number


def notify_booking(ctx: Context, actor: Member, trip: Trip, member: Member,
                   change: Change) -> None:
    """Log and email a sign-up change, then deal with what it leads to."""
    booking = change.booking
    ctx.record(actor, change.action, trip.id, member.id, status=booking.status.value,
               guests=list(booking.guests), **change.detail)
    notices.withdraw_booking_mail(ctx, trip.id, member.id)
    place = ("You have a place." if booking.status == GOING
             else "You are on the waiting list.")
    notices.queue(ctx, change.mail, member, trip, place=place,
                  guest_line=notices.guest_line(booking.guests))
    _offer_if_fits(ctx, trip, member, booking)
    settle(ctx, trip, free_places(ctx, trip))


# ---- leaving


def remove_booking(ctx: Context, actor: Member, trip: Trip, booking: Booking,
                   member_removed: bool = False) -> None:
    """Take a party off a trip or its queue. The only way a booking ends.

    Logs enough to put it back, and withdraws mail it made untrue. The caller
    then calls `settle`.
    """
    queue_position = position(ctx, booking)
    ctx.store.delete_booking(booking.id)
    notices.withdraw_booking_mail(ctx, trip.id, booking.member_id, gone=True)
    ctx.store.forget_reminders(trip.id, booking.member_id)  # rejoining earns a new one
    ctx.record(actor, Action.DROPPED_OUT, trip.id, booking.member_id,
               was=booking.status.value, guests=list(booking.guests), queue_number=booking.id,
               position=queue_position, member_removed=member_removed)


def drop_out(ctx: Context, actor: Member, trip: Trip, request: DropOut) -> None:
    """Leave a trip or its waiting list, or with guest_only just remove guests.

    The trip must be open and the member signed up.

    Raises Conflict (trip closed, not signed up, no guest), NotAllowed or
    NotFound.
    """
    ensure_open(ctx, trip)
    member = booking_member(ctx, actor, request.member_id)
    booking = ctx.store.booking(trip.id, member.id)
    if not booking:
        who = "You are" if member.id == actor.id else "That member is"
        raise Conflict(f"{who} not signed up for this trip.")
    free_before = free_places(ctx, trip)
    if request.guest_only:
        _remove_guests(ctx, actor, trip, member, booking)
    else:
        remove_booking(ctx, actor, trip, booking)
        kind = MailKind.DROPPED if actor.id == member.id else MailKind.DROPPED_BY_ORGANISER
        notices.queue(ctx, kind, member, trip)
    settle(ctx, trip, free_before)


def _remove_guests(ctx: Context, actor: Member, trip: Trip, member: Member,
                   booking: Booking) -> None:
    if not booking.guests:
        raise Conflict("There is no guest on this booking.")
    ctx.store.update_booking(booking.id, booking.status, ())
    ctx.record(actor, Action.REMOVED_GUEST, trip.id, member.id, guests=list(booking.guests))
    notices.withdraw_booking_mail(ctx, trip.id, member.id)
    place = ("You still have your place." if booking.status == GOING
             else "You keep your position on the waiting list.")
    notices.queue(ctx, MailKind.BOOKING_CHANGED, member, trip, place=place)
    _offer_if_fits(ctx, trip, member, replace(booking, guests=()))


def accept(ctx: Context, actor: Member, trip: Trip, request: Accept) -> dict[str, object]:
    """Take a place that came free in the late window.

    The trip must be open and the member on its waiting list with a party
    that fits. Accepting a place already held changes nothing.

    Raises Conflict (trip closed, not waiting, no longer room), NotAllowed or
    NotFound.
    """
    ensure_open(ctx, trip)
    member = booking_member(ctx, actor, request.member_id)
    booking = ctx.store.booking(trip.id, member.id)
    if not booking:
        raise Conflict("Only someone on the waiting list can accept a place.")
    if booking.status == WAITING:
        free = free_places(ctx, trip)
        if booking.party_size > free:
            raise Conflict("Sorry, there is no longer room. You are still on the waiting list.")
        kind = MailKind.GOING if actor.id == member.id else MailKind.ADDED_GOING
        _give_place(ctx, actor, trip, booking, Action.ACCEPTED, kind)
        settle(ctx, trip, free_places(ctx, trip))
    return {"status": GOING.value}

"""Creating, changing, cancelling and showing trips.

All functions run inside the caller's transaction and can raise sqlite3.Error.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from . import bookings, clock, notices
from .context import Context
from .errors import InvalidInput, NotFound
from .inputs import Cancellation, NewTrip, TripChanges
from .models import Action, BookingStatus, MailKind, Member, Page, Trip
from .store import Value


def get(ctx: Context, trip_id: int) -> Trip:
    """Raises NotFound."""
    trip = ctx.store.trip(trip_id)
    if not trip:
        raise NotFound("There is no such trip.")
    return trip


def _check_contacts(ctx: Context, member_ids: Sequence[int]) -> None:
    organisers = {m.id for m in ctx.store.organisers()}
    for member_id in member_ids:
        if member_id not in organisers:
            raise InvalidInput(f"contact {member_id} is not an organiser")


def create(ctx: Context, actor: Member, request: NewTrip) -> int:
    """Add a trip and return its id. `actor` must be an organiser, and is the
    contact unless others are named.

    Raises InvalidInput if it starts in the past or a contact is not a current
    organiser.
    """
    if request.starts_at <= ctx.now:
        raise InvalidInput("starts_at must be in the future")
    contacts = (actor.id,) if request.contacts is None else request.contacts
    _check_contacts(ctx, contacts)
    trip_id = ctx.store.add_trip(
        request.title, request.details, request.starts_at, request.places)
    ctx.store.set_contacts(trip_id, contacts)
    ctx.record(actor, Action.CREATED_TRIP, trip_id, title=request.title,
               starts_at=clock.iso(request.starts_at), places=request.places)
    return trip_id


@dataclass(frozen=True)
class Difference:
    """What an update would actually alter."""

    columns: dict[str, Value]
    logged: dict[str, object]  # name -> [old, new]
    contacts: tuple[int, ...] | None


def _validate(ctx: Context, trip: Trip, request: TripChanges) -> None:
    if request.starts_at is not None or request.places is not None:
        bookings.ensure_open(ctx, trip)
    if request.starts_at is not None and request.starts_at <= ctx.now:
        raise InvalidInput("starts_at must be in the future")
    if request.contacts is not None:
        _check_contacts(ctx, request.contacts)


def _difference(ctx: Context, trip: Trip, request: TripChanges) -> Difference:
    starts = request.starts_at
    proposed: list[tuple[str, Value, Value]] = [
        ("title", trip.title, request.title),
        ("details", trip.details, request.details),
        ("starts_at", clock.iso(trip.starts_at), clock.iso(starts) if starts else None),
        ("places", trip.places, request.places),
    ]
    columns: dict[str, Value] = {
        name: new for name, old, new in proposed if new is not None and new != old}
    logged: dict[str, object] = {
        name: [old, columns[name]] for name, old, _ in proposed if name in columns}
    contacts = None
    current = ctx.store.contact_ids(trip.id)
    if request.contacts is not None and request.contacts != current:
        contacts = request.contacts
        logged["contacts"] = [list(current), list(contacts)]
    return Difference(columns, logged, contacts)


def _summary_of_changes(ctx: Context, old: Trip, difference: Difference) -> str:
    """The lines of the "trip changed" email; empty if members need not hear."""
    lines = []
    if "title" in difference.columns:
        lines.append(f'The name has changed from "{old.title}".')
    if "starts_at" in difference.columns:
        was = clock.local_long(old.starts_at, ctx.config.zone)
        lines.append(f"The start has moved from {was}.")
    if "details" in difference.columns:
        lines.append("The details have been updated.")
    return "\n".join(lines)


def _tell_everyone(ctx: Context, trip: Trip, changes: str) -> None:
    unsent = {m.member_id: m.values.get("changes", "")
              for m in ctx.store.unsent_trip_mail(trip.id) if m.kind == MailKind.TRIP_CHANGED}
    ctx.store.delete_trip_mail(trip.id, [MailKind.TRIP_CHANGED])
    for _, member in ctx.store.booked_members(trip.id):
        if member.active:
            lines = f"{unsent.get(member.id, '')}\n{changes}".strip()
            notices.queue(ctx, MailKind.TRIP_CHANGED, member, trip, changes=lines)


def _forget_old_date(ctx: Context, trip: Trip) -> None:
    """A new start makes earlier reminders and offers wrong; new ones follow."""
    ctx.store.delete_trip_mail(trip.id, [MailKind.REMINDER, MailKind.OFFER])
    ctx.store.forget_reminders(trip.id)


def update(ctx: Context, actor: Member, trip: Trip, request: TripChanges) -> None:
    """Change a trip. `actor` must be an organiser. A new name, start or
    details is emailed to everyone signed up or waiting.

    The start and places can only change while the trip is open.

    Raises Conflict (cancelled or started) or InvalidInput (start in the past,
    contact not an organiser).
    """
    _validate(ctx, trip, request)
    difference = _difference(ctx, trip, request)
    if not difference.logged:
        return
    free_before = bookings.free_places(ctx, trip)
    ctx.store.update_trip(trip.id, difference.columns)
    if difference.contacts is not None:
        ctx.store.set_contacts(trip.id, difference.contacts)
    ctx.record(actor, Action.CHANGED_TRIP, trip.id, None, **difference.logged)
    updated = get(ctx, trip.id)
    moved = "starts_at" in difference.columns
    if moved:
        _forget_old_date(ctx, updated)
    notices.refresh_trip_mail(ctx, updated)
    changes = _summary_of_changes(ctx, trip, difference)
    if changes and not updated.cancelled and not bookings.has_started(ctx, trip):
        _tell_everyone(ctx, updated, changes)
    if moved or "places" in difference.columns:
        bookings.settle(ctx, updated, free_before, reoffer=moved)


def cancel(ctx: Context, actor: Member, trip: Trip, request: Cancellation) -> None:
    """Cancel an open trip and email everyone signed up or waiting. `actor`
    must be an organiser. It cannot be undone.

    Raises Conflict if it is already cancelled or has started.
    """
    bookings.ensure_open(ctx, trip)
    ctx.store.update_trip(trip.id, {"cancelled": True})
    ctx.store.delete_trip_mail(trip.id, list(MailKind))
    ctx.record(actor, Action.CANCELLED_TRIP, trip.id, reason=request.reason)
    reason = f"Reason: {request.reason}\n" if request.reason else ""
    for _, member in ctx.store.booked_members(trip.id):
        if member.active:
            notices.queue(ctx, MailKind.CANCELLED, member, trip, reason_line=reason)


def _summary(ctx: Context, viewer: Member, trip: Trip) -> dict[str, object]:
    booking = ctx.store.booking(trip.id, viewer.id)
    you: dict[str, object] | None = None
    if booking:
        you = {**bookings.status_reply(ctx, booking), "guests": list(booking.guests)}
    return {
        "id": trip.id,
        "title": trip.title,
        "details": trip.details,
        "starts_at": clock.iso(trip.starts_at),
        "starts_at_local": clock.local_short(trip.starts_at, ctx.config.zone),
        "places": trip.places,
        "places_taken": bookings.places_taken(ctx, trip.id),
        "cancelled": trip.cancelled,
        "contacts": list(ctx.store.contact_ids(trip.id)),
        "you": you,
    }


def listing(ctx: Context, viewer: Member, include_past: bool,
            page: Page) -> dict[str, object]:
    """Soonest first. Trips that have started are left out unless asked for."""
    after = None if include_past else ctx.now
    return {
        "trips": [_summary(ctx, viewer, t) for t in ctx.store.trips(page, after)],
        "total": ctx.store.trip_count(after), "limit": page.limit, "offset": page.offset,
    }


def short_name(name: str) -> str:
    """ "Mary Olsen" becomes "Mary O." """
    words = name.split()
    return f"{words[0]} {words[-1][0].upper()}." if len(words) > 1 else name


def view(ctx: Context, viewer: Member, trip: Trip) -> dict[str, object]:
    """One trip. Organisers see everyone with phone numbers; a member with a
    place sees others' short names; anyone else sees only the counts."""
    result = _summary(ctx, viewer, trip)
    booked = ctx.store.booked_members(trip.id)
    if viewer.organiser:
        for status in BookingStatus:
            result[status.value] = [{
                "member_id": member.id, "name": member.name, "phone": member.phone,
                "guests": list(booking.guests),
                "guest_name": ", ".join(booking.guests) or None,
            } for booking, member in booked if booking.status == status]
        return result
    own = ctx.store.booking(trip.id, viewer.id)
    if own and own.status == BookingStatus.GOING:
        others = []
        for booking, member in booked:
            if (booking.status == BookingStatus.GOING and member.id != viewer.id
                    and not member.hidden):
                count = len(booking.guests)
                extra = "" if not count else " + guest" if count == 1 else f" + {count} guests"
                others.append({"name": short_name(member.name) + extra})
        result["going"] = others
    return result

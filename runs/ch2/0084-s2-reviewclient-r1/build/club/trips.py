"""Setting up trips and showing them."""

from __future__ import annotations

import dataclasses

from . import bookings, notices, rules, times, validate
from .app import Unit
from .errors import Refused
from .models import Action, Booking, BookingStatus, MailKind, Member, Trip

DETAIL_FIELDS = ("title", "description", "starts_at", "places")


def get(unit: Unit, trip_id: int) -> Trip:
    """Raises Refused (404) if there is no such trip, and sqlite3.Error."""
    trip = unit.store.trip(trip_id)
    if not trip:
        raise Refused("There is no such trip.", 404)
    return trip


def create(unit: Unit, actor: Member, body: dict[str, object]) -> int:
    """Set up a trip with `actor` (an organiser) as its contact, and return its id.

    Raises Refused (400) for a bad or missing field, and sqlite3.Error.
    """
    title = validate.title(body.get("title"))
    description = validate.description(body.get("description"))
    starts_at = validate.future_time(body.get("starts_at"), "starts_at", unit.now)
    places = validate.places(body.get("places"))
    trip_id = unit.store.insert_trip(title, description, starts_at, places)
    unit.store.set_contacts(trip_id, [actor.id])
    unit.log(actor, Action.CREATED_TRIP, trip_id=trip_id,
             details={"title": title, "starts_at": starts_at, "places": places})
    return trip_id


def update(unit: Unit, actor: Member, trip_id: int, body: dict[str, object]) -> None:
    """Change any of a trip's details or its contacts. `actor` must be an organiser.

    Details of a cancelled or started trip cannot change (Refused 409); contacts can.
    Raises Refused (404) for no such trip, (400) for a bad value, and sqlite3.Error.
    """
    trip = get(unit, trip_id)
    # Contacts can change at any time, since replies to old mail still need someone.
    if any(field in body for field in DETAIL_FIELDS):
        bookings.check_open(unit, trip)
    new = _apply_trip_changes(unit, trip, body)
    changes: dict[str, object] = {
        field: [getattr(trip, field), getattr(new, field)]
        for field in DETAIL_FIELDS if getattr(trip, field) != getattr(new, field)}
    free_before = bookings.free_places(unit, trip)
    unit.store.save_trip(new)
    if "contacts" in body:
        changes["contacts"] = _set_contacts(unit, trip_id, body["contacts"])
    if not changes:
        return
    unit.log(actor, Action.CHANGED_TRIP, trip_id=trip_id, details=changes)
    _notify_trip_changed(unit, trip, new)
    bookings.settle(unit, new, free_before)


def _apply_trip_changes(unit: Unit, trip: Trip, body: dict[str, object]) -> Trip:
    """The trip as `body` would have it. Raises Refused (400) for a bad value."""
    new = trip
    if "title" in body:
        new = dataclasses.replace(new, title=validate.title(body["title"]))
    if "description" in body:
        new = dataclasses.replace(new, description=validate.description(body["description"]))
    if "starts_at" in body:
        new = dataclasses.replace(
            new, starts_at=validate.future_time(body["starts_at"], "starts_at", unit.now))
    if "places" in body:
        new = dataclasses.replace(new, places=validate.places(body["places"]))
    return new


def _set_contacts(unit: Unit, trip_id: int, value: object) -> list[int]:
    if not isinstance(value, list):
        raise validate.bad("contacts must be a list of organiser ids")
    ids = [validate.record_id(item, "each contact") for item in value]
    for member_id in ids:
        member = unit.store.member(member_id)
        if not member or not member.active or not member.organiser:
            raise validate.bad(f"member {member_id} is not an organiser")
    unit.store.set_contacts(trip_id, ids)
    return ids


def _notify_trip_changed(unit: Unit, old: Trip, new: Trip) -> None:
    """Email those booked if the title or time moved. Everyone keeps their place."""
    note = []
    if old.starts_at != new.starts_at:
        was = times.local_long(times.parse(old.starts_at), unit.settings.zone)
        note.append(f"It was due to start on {was}.")
    if old.title != new.title:
        note.append(f"It used to be called \"{old.title}\".")
    if note:
        notices.tell_everyone_booked(unit, new, MailKind.TRIP_CHANGED, " ".join(note))


def cancel(unit: Unit, actor: Member, trip_id: int, reason: object) -> None:
    """Cancel for good and email everyone booked. `actor` must be an organiser.

    Raises Refused: 404 for no such trip, 409 if already cancelled or started, 400 for a
    bad reason. Also sqlite3.Error.
    """
    trip = get(unit, trip_id)
    bookings.check_open(unit, trip)
    why = validate.reason(reason)
    unit.store.save_trip(dataclasses.replace(trip, cancelled=True))
    unit.log(actor, Action.CANCELLED_TRIP, trip_id=trip_id, details={"reason": why})
    notices.tell_everyone_booked(unit, trip, MailKind.CANCELLED,
                                 f"Reason: {why}" if why else "")


def _full_entry(booking: Booking) -> dict[str, object]:
    member = booking.member
    entry: dict[str, object] = {"member_id": member.id, "name": member.name,
                                "phone": member.phone}
    if booking.guests:
        entry["guest_name"] = ", ".join(booking.guests)
    return entry


def _public_entry(booking: Booking) -> dict[str, object]:
    entry: dict[str, object] = {"name": rules.short_name(booking.member.name)}
    if booking.guests:
        entry["guests"] = len(booking.guests)  # guests' names stay private
    return entry


def view(unit: Unit, viewer: Member, trip: Trip, detail: bool = False) -> dict[str, object]:
    """A trip as this viewer is allowed to see it. `detail` adds the people on it.

    Raises sqlite3.Error.
    """
    trip_view: dict[str, object] = {
        "id": trip.id,
        "title": trip.title,
        "description": trip.description,
        "starts_at": trip.starts_at,
        "starts_at_local": times.local_short(times.parse(trip.starts_at), unit.settings.zone),
        "places": trip.places,
        "places_taken": bookings.places_taken(unit, trip.id),
        "cancelled": trip.cancelled,
    }
    mine = bookings.standing(unit, trip.id, viewer.id)
    booking = unit.store.booking(trip.id, viewer.id)
    if mine and booking:
        trip_view["my_booking"] = dict(mine.as_reply(), guests=list(booking.guests))
    if viewer.organiser:
        contacts = unit.store.active_contacts(trip.id)
        trip_view["contacts"] = sorted(contact.id for contact in contacts)
        if detail:
            for status in (BookingStatus.GOING, BookingStatus.WAITING):
                trip_view[status.value] = [
                    _full_entry(booking) for booking in unit.store.bookings(trip.id, status)]
    elif detail and mine and mine.status is BookingStatus.GOING:
        trip_view["going"] = [
            _public_entry(booking)
            for booking in unit.store.bookings(trip.id, BookingStatus.GOING)
            if booking.member.id != viewer.id]
    return trip_view


def listing(unit: Unit, viewer: Member, include_past: bool, limit: int,
            offset: int) -> list[dict[str, object]]:
    """Soonest first. Cancelled trips stay, so they do not just vanish."""
    page = unit.store.trips_page(unit.now_iso(), include_past, limit, offset)
    return [view(unit, viewer, trip) for trip in page]

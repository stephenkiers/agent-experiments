"""Emails about trips."""

from __future__ import annotations

from . import mail, times
from .app import Unit
from .errors import NotAMember
from .models import BookingStatus, MailKind, Member, Trip


def organiser_addresses(unit: Unit, trip_id: int) -> list[str]:
    """Where replies about a trip go: its contacts, or else the club address."""
    contacts = unit.store.active_contacts(trip_id)
    return [contact.email for contact in contacts] or [unit.settings.club_contact]


def _when(unit: Unit, trip: Trip) -> str:
    return times.local_long(times.parse(trip.starts_at), unit.settings.zone)


def tell(unit: Unit, trip: Trip, member_id: int, kind: MailKind, *, by_line: str = "",
         note: str = "", free: int | None = None) -> None:
    """Email one current member about a trip, mentioning any guests on their booking.

    Raises NotAMember if there is no such current member, so callers who may meet a
    removed member must skip them first. Also raises sqlite3.Error.
    """
    member = unit.store.member(member_id)
    if not member or not member.active:
        raise NotAMember(f"cannot email member {member_id}: not a current member")
    booking = unit.store.booking(trip.id, member_id)
    guests = booking.guests if booking else ()
    context = {
        "name": member.name,
        "title": trip.title,
        "when": _when(unit, trip),
        "details": trip.description,
        "guest_line": f"Your guest: {', '.join(guests)}" if guests else "",
        "by_line": by_line,
        "note": note,
    }
    if free is not None:
        context["free"] = str(free)
    mail.queue(unit, member.email, kind, context,
               reply_to=organiser_addresses(unit, trip.id),
               expires_at=None if kind is MailKind.CANCELLED else trip.starts_at)


def tell_everyone_booked(unit: Unit, trip: Trip, kind: MailKind, note: str) -> None:
    """Email all current members going or waiting. Raises sqlite3.Error."""
    for status in (BookingStatus.GOING, BookingStatus.WAITING):
        for booking in unit.store.bookings(trip.id, status):
            if booking.member.active:
                tell(unit, trip, booking.member.id, kind, note=note)


def tell_contacts(unit: Unit, trip: Trip, member: Member, news: str) -> None:
    """Let the trip's organisers know of late news that may need a phone call.

    Raises sqlite3.Error.
    """
    context = {
        "title": trip.title,
        "when": _when(unit, trip),
        "member": member.name,
        "phone": member.phone or "no number",
        "news": news,
        "waiting": str(len(unit.store.bookings(trip.id, BookingStatus.WAITING))),
    }
    addresses = organiser_addresses(unit, trip.id)
    for address in addresses:
        mail.queue(unit, address, MailKind.ORGANISER_NOTICE, context,
                   reply_to=[], expires_at=trip.starts_at)

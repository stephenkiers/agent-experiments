"""Putting email on the queue. Delivery happens after the transaction commits."""
from typing import List, Optional

from .clock import local_long
from .models import BookingStatus, MailKind, Member, Trip
from .unit import Unit


def queue_email(unit: Unit, kind: MailKind, recipient: Optional[Member],
                trip: Optional[Trip] = None, to_addr: str = "", **words: str) -> None:
    """Queue one email to a member, or to `to_addr` when there is no member.

    A member's address is looked up when the mail is sent, so corrections apply.
    """
    context = {"club_contact": unit.club_contact(), "site": unit.settings.site_url, **words}
    if recipient is not None:
        context["name"] = recipient.name
    if trip is not None:
        context["trip"] = trip.title
        context["when"] = local_long(trip.starts_at, unit.settings.zone)
    unit.repo.add_mail(kind, recipient.id if recipient else None, trip.id if trip else None,
                       to_addr, context, unit.now)


def email_member_about_trip(unit: Unit, kind: MailKind, member_id: int, trip: Trip,
                            **words: str) -> None:
    """Email a member about a trip; removed members are not emailed."""
    member = unit.repo.active_member(member_id)
    if member:
        queue_email(unit, kind, member, trip, **words)


def email_everyone_on_trip(unit: Unit, kind: MailKind, trip: Trip, **words: str) -> None:
    for status in BookingStatus:
        for seat in unit.repo.seats(trip.id, status):
            email_member_about_trip(unit, kind, seat.member.id, trip, **words)


def email_trip_organisers(unit: Unit, kind: MailKind, trip: Trip, **words: str) -> None:
    """Email the trip's contacts (else the club contact), except whoever is acting."""
    contacts: List[Member] = unit.repo.contacts(trip.id)
    for contact in contacts:
        if unit.actor is None or contact.id != unit.actor.id:
            queue_email(unit, kind, contact, trip, **words)
    if not contacts:
        address = unit.club_contact()
        if unit.actor is None or address != unit.actor.email:
            queue_email(unit, kind, None, trip, to_addr=address, **words)

"""Queuing email, and keeping what is still queued true.

Mail can wait a long time when the mail service is down, so whatever changes a
trip or a booking must also withdraw or rewrite what has not yet gone.
"""
from __future__ import annotations

from collections.abc import Collection

from . import limits, logs
from .context import Work
from .models import MailKind, Recipient, Trip

OFFERS = frozenset({MailKind.PLACE_FREE, MailKind.PLACE_FREE_FOR_ONE})
# Each of these stops being true if the member's booking is dropped or the trip is off.
BOOKING_NEWS = OFFERS | {
    MailKind.REMINDER, MailKind.PROMOTED, MailKind.ADDED_GOING, MailKind.ADDED_WAITING,
    MailKind.GUEST_REMOVED, MailKind.GUEST_RENAMED, MailKind.TRIP_CHANGED, MailKind.REOPENED,
}


def send(work: Work, kind: MailKind, to: Recipient, values: dict[str, str] | None = None,
         trip: Trip | None = None, expires_at: int | None = None) -> None:
    """Queue an email; it goes out after this transaction commits.

    `values` must cover the template's own placeholders. Mail about a trip is
    retried until the trip starts. Raises sqlite3.Error.
    """
    values = dict(values or {}, name=to.name, site=work.config.site_url)
    if trip is not None:
        values.update(title=trip.title, when=work.when(trip.starts_at))
    if expires_at is None:
        expires_at = trip.starts_at if trip else work.now + limits.MAIL_EXPIRY_SECONDS
    work.db.queue_mail(kind, to.email, values, trip.id if trip else None, to.member_id,
                       logs.request_id.get(), work.now, expires_at)


def club_contact(work: Work) -> str:
    """club_contact if set, otherwise an organiser who is one today."""
    if work.config.club_contact:
        return work.config.club_contact
    organisers = [member.email for member in work.db.organisers()]
    configured = work.app.organiser_email
    for address in organisers:
        if address.casefold() == configured.casefold():
            return address
    return organisers[0] if organisers else configured


def reply_to(work: Work, trip_id: int | None) -> list[str]:
    """A trip's contacts, or the club address if there are none."""
    contacts = work.db.contacts(trip_id) if trip_id is not None else []
    return [member.email for member in contacts] or [club_contact(work)]


def withdraw(work: Work, trip: Trip, kinds: Collection[MailKind],
             member_id: int | None = None) -> None:
    """Delete unsent mail of these kinds, for one member or everyone on the trip."""
    for mail in work.db.unsent_trip_mail(trip.id):
        if mail.kind in kinds and member_id in (None, mail.member_id):
            work.db.delete_mail(mail.id)
            if mail.kind is MailKind.REMINDER and mail.member_id is not None:
                # It never went, so it is still owed if they are due one again.
                work.db.forget_reminder(trip.id, mail.member_id, trip.schedule)


def rewrite(work: Work, trip: Trip, changes: dict[str, str],
            member_id: int | None = None) -> None:
    """Bring values in unsent mail about a trip up to date, and its expiry."""
    for mail in work.db.unsent_trip_mail(trip.id):
        if member_id in (None, mail.member_id):
            updated = {key: changes.get(key, value) for key, value in mail.values.items()}
            work.db.rewrite_mail(mail.id, updated, trip.starts_at)

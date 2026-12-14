"""Composes the mail about trips: fills in the values the templates use.

Everything here runs in the caller's transaction and raises only sqlite3.Error.
"""

from __future__ import annotations

from typing import List, Mapping, Optional

from . import clock, limits, mail
from .context import Work
from .models import MailKind, Recipient, Trip


def contacts(work: Work, trip_id: int) -> List[Recipient]:
    """Who answers for a trip: its contacts, or the club address if it has none."""
    found = [Recipient.of(member) for member in work.store.contacts(trip_id)]
    if found:
        return found
    address = work.config.club_contact
    owner = work.store.member_by_email(address)
    return [Recipient.of(owner) if owner else Recipient(address, "organiser", None)]


def tell(work: Work, kind: MailKind, to: Recipient, trip: Trip,
         extra: Optional[Mapping[str, str]] = None) -> None:
    """Queue one mail about `trip`. Replies go to the trip's contacts."""
    values = {
        "name": to.name,
        "title": trip.title,
        "when": clock.local_long(trip.starts_at, work.config.zone),
        "trip_link": work.config.link(f"trips/{trip.id}"),
        **(extra or {}),
    }
    expires_at = trip.starts_at
    if kind is not MailKind.REMINDER:  # a reminder is worth sending right up to the start
        expires_at = min(expires_at, work.now + work.config.mail_retry_hours * limits.SECONDS_PER_HOUR)
    mail.queue(
        work.store, kind, to.email, values, now=work.now, expires_at=expires_at,
        member_id=to.member_id, trip_id=trip.id,
        reply_to=[contact.email for contact in contacts(work, trip.id)],
    )


def tell_contacts(work: Work, kind: MailKind, trip: Trip, extra: Mapping[str, str]) -> None:
    """Queue one mail to each of the trip's contacts."""
    for contact in contacts(work, trip.id):
        tell(work, kind, contact, trip, extra)

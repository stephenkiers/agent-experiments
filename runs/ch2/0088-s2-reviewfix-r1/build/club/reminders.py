"""One reminder to each member with a place, for each start time the trip has had.

The record of what was sent is written in the same transaction as the email is
queued, so a restart neither loses nor repeats one.
"""
from __future__ import annotations

from . import clock, notices
from .context import Work
from .models import MailKind, Recipient, Status, Trip


def send_due(work: Work, trip: Trip) -> None:
    """Queue any reminder now owed. Safe to call as often as you like.

    Raises sqlite3.Error.
    """
    if trip.cancelled or trip.starts_at <= work.now:
        return
    due = clock.reminder_due(trip.starts_at, work.config.zone,
                             work.config.reminder_days, work.config.reminder_hour)
    if work.now < due:
        return
    for booking in work.db.bookings(trip.id, Status.GOING):
        member = work.db.member(booking.member_id)
        if (member is None or not member.active
                or work.db.has_reminder(trip.id, member.id, trip.schedule)):
            continue
        work.db.add_reminder(trip.id, member.id, trip.schedule)
        notices.send(work, MailKind.REMINDER, Recipient.of(member), trip=trip)

"""The reminder before a trip: once per member for each date the trip has had."""

from __future__ import annotations

from . import clock, limits, notify
from .context import Work
from .models import MailKind, Recipient, Trip


def due_at(work: Work, trip: Trip) -> int:
    """When the trip's reminder falls due, in epoch seconds. Pure; cannot fail for valid input."""
    config = work.config
    return clock.local_days_before(trip.starts_at, config.reminder_days, config.reminder_hour, config.zone)


def send_due(work: Work) -> None:
    """Queue reminders that are due and not yet queued, up to a batch per trip; the
    next call takes the rest. Safe to call at any time, which covers restarts, late
    sign-ups and promotions alike. Raises sqlite3.Error."""
    for trip in work.store.open_trips(work.now):
        if work.now < due_at(work, trip):
            continue
        for attendee in work.store.unreminded(trip, limits.REMINDER_BATCH):
            guest = attendee.booking.guest_name
            guest_line = f"Your guest {guest} has a place too.\n" if guest else ""
            notify.tell(work, MailKind.REMINDER, Recipient.of(attendee.member), trip,
                        {"guest_line": guest_line})
            work.store.mark_reminded(trip, attendee.member.id)

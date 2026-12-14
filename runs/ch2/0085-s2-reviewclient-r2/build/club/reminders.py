"""The reminder sent before a trip to everyone with a place."""

from __future__ import annotations

import sqlite3
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from .config import Settings
from .context import Club
from .models import MailKind, Trip
from .notes import guest_note
from .store import bookings as booking_store
from .store import mail as mail_store
from .store import trips as trip_store

# With reminder_days 0 the hour could fall after the start; send at least this long before.
MIN_NOTICE = timedelta(hours=1)
BATCH_SIZE = 200


def due_at(settings: Settings, starts_at: datetime) -> datetime:
    """`reminder_hour` club time, `reminder_days` before the day of the trip."""
    zone = ZoneInfo(settings.timezone)
    day = starts_at.astimezone(zone).date() - timedelta(days=settings.reminder_days)
    due = datetime.combine(day, time(settings.reminder_hour), tzinfo=zone)
    return min(due, starts_at - MIN_NOTICE)


def queue_due(club: Club, conn: sqlite3.Connection) -> None:
    """Queue any reminder that is due and not yet sent for the trip's current time.

    This covers the scheduled send, late sign-ups and promotions, a changed trip
    time, and catching up after the server has been off. Call inside a
    transaction. Raises ClockError, OSError and sqlite3.Error.
    """
    settings, now = club.settings(), club.now()
    last_id = 0
    while True:
        trips = trip_store.upcoming(conn, now, last_id, BATCH_SIZE)
        if not trips:
            return
        for trip in trips:
            if now >= due_at(settings, trip.starts_at):
                _remind(club, conn, trip)
        last_id = trips[-1].id


def _remind(club: Club, conn: sqlite3.Connection, trip: Trip) -> None:
    # Each recorded reminder leaves the query, so this ends.
    while entries := booking_store.awaiting_reminder(conn, trip, BATCH_SIZE):
        for entry in entries:
            booking_store.record_reminder(conn, trip, entry.member.id)
            # An unsent reminder for an earlier time would now be wrong.
            mail_store.drop_pending_reminders(conn, trip.id, entry.member.id)
            club.trip_mail(conn, MailKind.REMINDER, entry.member, trip,
                           guest=guest_note(MailKind.REMINDER, entry.booking.guests))

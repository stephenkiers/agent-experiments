"""The one reminder each person with a place gets before a trip."""

import logging
from datetime import datetime, time, timedelta, timezone

from . import mail
from .clock import parse_time

log = logging.getLogger("club")


def due_at(trip, config):
    """`reminder_hour` club time, `reminder_days` days before the trip's local date."""
    starts = parse_time(trip["starts_at"])
    day = starts.astimezone(config.timezone).date() - timedelta(days=config.reminder_days)
    due = datetime.combine(day, time(config.reminder_hour), config.timezone)
    # With reminder_days = 0 an early walk could start before the reminder hour.
    return min(due.astimezone(timezone.utc), starts - timedelta(hours=1))


def _owed(tx):
    """Yield (trip, booking) for every reminder that should have gone by now and has not."""
    for trip in tx.state["trips"].values():
        if trip["cancelled"] or tx.now >= parse_time(trip["starts_at"]):
            continue
        if tx.now < due_at(trip, tx.config):
            continue
        for booking in trip["bookings"]:
            if booking["status"] == "going" and booking["member_id"] not in trip["reminded"]:
                yield trip, booking


def any_due(tx):
    return next(_owed(tx), None) is not None


def send_due(tx):
    for trip, booking in list(_owed(tx)):
        mail.reminder(tx, trip, booking)
        trip["reminded"].append(booking["member_id"])

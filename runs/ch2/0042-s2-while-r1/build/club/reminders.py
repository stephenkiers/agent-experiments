"""Reminders before a trip."""
from datetime import datetime, time, timedelta

from . import clock, messages
from .bookings import SELECT


def due_at(config, starts_at):
    """`reminder_hour` club time, `reminder_days` before the day of the trip."""
    day = clock.parse(starts_at).astimezone(config.zone).date()
    day -= timedelta(days=config.reminder_days)
    return datetime.combine(day, time(config.reminder_hour), tzinfo=config.zone)


def send_due(ctx, conn):
    """Remind everyone with a place who is due one and hasn't had it.

    This one rule also covers people who get a place after the reminder time,
    and reminders missed while the server was stopped.
    """
    now = ctx.clock.now()
    trips = conn.execute("SELECT * FROM trips WHERE NOT cancelled AND starts_at > ?",
                         (clock.format(now),)).fetchall()
    for trip in trips:
        if now < due_at(ctx.config, trip["starts_at"]):
            continue
        due = conn.execute(SELECT + "WHERE trip_id = ? AND going AND NOT reminded",
                           (trip["id"],)).fetchall()
        for booking in due:
            messages.reminder(ctx, conn, trip, booking)
            conn.execute("UPDATE bookings SET reminded = 1 WHERE id = ?", (booking["id"],))

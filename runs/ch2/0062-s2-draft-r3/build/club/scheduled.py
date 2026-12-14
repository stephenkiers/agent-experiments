"""Work that falls due at a set time: reminders and the empty-place alert.

`run` looks at what is due now rather than at timers, so anything missed while
the service was off is sent when it starts, and running it twice sends nothing new.
"""
from datetime import datetime, time, timedelta

from . import bookings, notices
from .clock import HOUR


def reminder_time(ctx, trip):
    """`reminder_hour` club time, `reminder_days` calendar days before the trip."""
    zone = ctx.config.zone
    day = datetime.fromtimestamp(trip["starts_at"], zone).date()
    day -= timedelta(days=ctx.config.reminder_days)
    return datetime.combine(day, time(ctx.config.reminder_hour), zone).timestamp()


def run(ctx):
    trips = ctx.db.execute(
        "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?", (ctx.now,)
    ).fetchall()
    for trip in trips:
        if ctx.now >= reminder_time(ctx, trip):
            _send_reminders(ctx, trip)
        if (
            not trip["empty_alert_sent"]
            and trip["starts_at"] - ctx.now <= ctx.config.empty_place_alert_hours * HOUR
        ):
            _alert_if_empty(ctx, trip)


def _send_reminders(ctx, trip):
    for booking in bookings.of_trip(ctx, trip["id"], "going"):
        new = ctx.db.execute(
            "INSERT OR IGNORE INTO reminders_sent VALUES (?, ?, ?)",
            (trip["id"], booking["member_id"], trip["time_version"]),
        ).rowcount
        if new:
            notices.reminder(ctx, trip, booking)


def _alert_if_empty(ctx, trip):
    free = bookings.free_places(ctx, trip)
    if free > 0:
        waiting = len(bookings.of_trip(ctx, trip["id"], "waiting"))
        notices.empty_places(ctx, trip, free, waiting)
        ctx.db.execute("UPDATE trips SET empty_alert_sent = 1 WHERE id = ?", (trip["id"],))

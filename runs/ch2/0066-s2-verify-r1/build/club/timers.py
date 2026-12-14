"""Things that happen because of the time: reminders and empty-place alerts.

`run_due` looks at what is due and not yet done, so it is safe to call as often
as we like, and anything missed while the server was off is done on restart
(unless the trip has started by then).
"""

from datetime import datetime, time, timedelta

from . import bookings, clock, notices


def reminder_time(config, trip):
    day = bookings.starts(trip).astimezone(config.zone).date() - timedelta(days=config.reminder_days)
    return datetime.combine(day, time(config.reminder_hour), tzinfo=config.zone)


def run_due(ctx):
    upcoming = ctx.all("SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?",
                       clock.format(ctx.now))
    for trip in upcoming:
        if ctx.now >= reminder_time(ctx.config, trip):
            _send_reminders(ctx, trip)
        alert_from = bookings.starts(trip) - timedelta(hours=ctx.config.empty_place_alert_hours)
        if not trip["empty_alert_sent"] and ctx.now >= alert_from:
            _alert_empty_places(ctx, trip)


def _send_reminders(ctx, trip):
    """Also catches anyone who got a place after the reminder time."""
    for booking in bookings.in_status(ctx, trip["id"], "going"):
        new = ctx.run("INSERT OR IGNORE INTO reminders_sent VALUES (?, ?)",
                      trip["id"], booking["member_id"]).rowcount
        if new:
            notices.reminder(ctx, booking, trip, booking)


def _alert_empty_places(ctx, trip):
    """Once per trip, to its contacts, as soon as a place is empty this close to it."""
    free = trip["places"] - bookings.places_taken(ctx, trip["id"])
    if free <= 0:
        return
    rows = ctx.all("SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id "
                   "WHERE c.trip_id = ? AND m.active = 1", trip["id"])
    waiting = len(bookings.in_status(ctx, trip["id"], "waiting"))
    for address in [row["email"] for row in rows] or [ctx.config.club_contact]:
        notices.empty_places(ctx, address, trip, free, waiting)
    ctx.run("UPDATE trips SET empty_alert_sent = 1 WHERE id = ?", trip["id"])

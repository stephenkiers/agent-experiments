"""Things that happen because of the time: reminders and empty-place alerts.

`run_due` sends whatever is due and not yet sent, so it can be run as often as we
like, and catches up after a restart.
"""

from datetime import datetime, time, timedelta

from . import bookings, mail, trips
from .config import parse_time


def reminder_time(ctx, starts_at):
    """`reminder_hour` club time, `reminder_days` before the day of the trip."""
    zone = ctx.config.zone
    day = parse_time(starts_at).astimezone(zone).date() - timedelta(days=ctx.config.reminder_days)
    return datetime.combine(day, time(ctx.config.reminder_hour), zone)


def run_due(ctx):
    upcoming = ctx.all(
        "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?", ctx.now_text
    )
    for trip in upcoming:
        _send_reminders(ctx, trip)
        _alert_empty_places(ctx, trip)


def _send_reminders(ctx, trip):
    # Includes anyone who got a place after the reminder time had passed.
    if ctx.now < reminder_time(ctx, trip["starts_at"]):
        return
    names = [mail.short_name(c["name"]) for c in trips.contacts(ctx, trip["id"])]
    for booking in bookings.bookings_for(ctx, trip["id"], "going"):
        if not booking["reminded"]:
            mail.reminder(ctx, booking, trip, booking["guest_name"], names)
            ctx.run("UPDATE bookings SET reminded = 1 WHERE id = ?", booking["id"])


def _alert_empty_places(ctx, trip):
    """Tell the contacts, once, if a place is empty close to the start."""
    notice = timedelta(hours=ctx.config.empty_place_alert_hours)
    if trip["empty_alert_sent"] or parse_time(trip["starts_at"]) - ctx.now > notice:
        return
    free = bookings.free_places(ctx, trip)
    if free <= 0:
        return  # a place may still be given up before the start
    recipients = trips.contacts(ctx, trip["id"]) or ctx.all(
        "SELECT * FROM members WHERE organiser = 1 AND active = 1"
    )
    waiting = len(bookings.bookings_for(ctx, trip["id"], "waiting"))
    for contact in recipients:
        mail.empty_places(ctx, contact, trip, free, waiting)
    ctx.run("UPDATE trips SET empty_alert_sent = 1 WHERE id = ?", trip["id"])

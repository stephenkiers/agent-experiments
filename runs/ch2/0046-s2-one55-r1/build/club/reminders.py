"""The one reminder each person going gets before a trip."""

from datetime import datetime, time, timedelta

from . import notices
from .settings import parse_time


def send_due(ctx):
    """Queue every reminder that is due and not yet sent.

    This also covers someone who gets a place after the reminder time, and a
    server that was stopped when the time passed. Nothing is sent once a trip
    has started.
    """
    settings = ctx.settings
    for trip in ctx.all("SELECT * FROM trips WHERE NOT cancelled"):
        starts = parse_time(trip["starts_at"])
        if ctx.now >= starts:
            continue
        trip_date = starts.astimezone(settings.timezone).date()
        due = datetime.combine(trip_date - timedelta(days=settings.reminder_days),
                               time(settings.reminder_hour), settings.timezone)
        if ctx.now < due:
            continue
        unreminded = ctx.all(
            "SELECT m.*, b.guest_name FROM bookings b JOIN members m ON m.id = b.member_id"
            " WHERE b.trip_id = ? AND b.status = 'going' AND m.active AND NOT EXISTS"
            " (SELECT 1 FROM reminders r WHERE r.trip_id = b.trip_id"
            "  AND r.member_id = b.member_id AND r.trip_date = ?)",
            trip["id"], trip_date.isoformat())
        for member in unreminded:
            notices.reminder(ctx, member, trip, member["guest_name"])
            ctx.run("INSERT INTO reminders VALUES (?, ?, ?)",
                    trip["id"], member["id"], trip_date.isoformat())

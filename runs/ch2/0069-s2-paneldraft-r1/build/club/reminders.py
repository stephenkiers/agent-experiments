"""One reminder per person for each time a trip is set to."""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from . import mail


def due_at(settings, starts_at):
    """reminder_hour, club time, reminder_days before the day of the trip."""
    zone = ZoneInfo(settings["timezone"])
    day = datetime.fromtimestamp(starts_at, zone).date() - timedelta(days=settings["reminder_days"])
    return datetime.combine(day, time(settings["reminder_hour"]), zone).timestamp()


def queue_due(ctx):
    """Queue every reminder that is owed. Covers the set time, late sign-ups and restarts."""
    owed = ctx.all(
        "SELECT b.member_id, t.id AS trip_id, m.name, m.email FROM bookings b "
        "JOIN trips t ON t.id = b.trip_id JOIN members m ON m.id = b.member_id "
        "WHERE b.status = 'going' AND m.active AND NOT t.cancelled AND t.starts_at > ? "
        "AND NOT EXISTS (SELECT 1 FROM reminders r WHERE r.trip_id = t.id "
        "AND r.member_id = m.id AND r.time_version = t.time_version) "
        "ORDER BY t.id, b.id", ctx.now)
    for row in owed:
        trip = ctx.one("SELECT * FROM trips WHERE id = ?", row["trip_id"])
        if ctx.now < due_at(ctx.settings, trip["starts_at"]):
            continue
        ctx.run("INSERT INTO reminders VALUES (?, ?, ?)",
                trip["id"], row["member_id"], trip["time_version"])
        mail.queue(ctx, "reminder", row["email"], row["member_id"], trip, name=row["name"])

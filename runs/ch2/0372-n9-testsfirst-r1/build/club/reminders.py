"""One reminder per person per trip date, to those with a place."""
import datetime as dt

from . import clock


def due_at(starts_at, config):
    """reminder_hour, club time, reminder_days before the day of the trip."""
    day = clock.parse(starts_at).astimezone(config.zone).date()
    day -= dt.timedelta(days=config.reminder_days)
    return dt.datetime.combine(day, dt.time(config.reminder_hour), tzinfo=config.zone)


def send_due(ctx):
    upcoming = ctx.all("SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?",
                       clock.stamp(ctx.now))
    for trip in upcoming:
        if ctx.now < due_at(trip["starts_at"], ctx.config):
            continue
        unreminded = ctx.all(
            "SELECT * FROM bookings b WHERE b.trip_id = ? AND b.status = 'going' AND NOT EXISTS"
            " (SELECT 1 FROM reminders r WHERE r.trip_id = b.trip_id"
            "  AND r.member_id = b.member_id AND r.schedule = ?)", trip["id"], trip["schedule"])
        for booking in unreminded:
            ctx.run("INSERT INTO reminders VALUES (?, ?, ?)",
                    trip["id"], booking["member_id"], trip["schedule"])
            ctx.email(ctx.member(booking["member_id"]), "reminder", trip,
                      guest_name=booking["guest_name"])

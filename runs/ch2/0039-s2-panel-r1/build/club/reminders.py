"""The reminder before each trip."""
from . import bookings, clock, notices


def queue_due(ctx):
    """Queue every reminder that is due and has not been queued before.

    This covers the set time, a restart after it, and anyone who gets a place
    after it has passed.
    """
    trips = ctx.all("SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?", ctx.now)
    for trip in trips:
        if ctx.time < ctx.settings.reminder_due(clock.parse(trip["starts_at"])):
            continue
        for booking in bookings.for_trip(ctx, trip["id"], "going"):
            new = ctx.run(
                "INSERT OR IGNORE INTO reminders (trip_id, member_id, starts_at)"
                " VALUES (?, ?, ?)", trip["id"], booking["member_id"], trip["starts_at"]).rowcount
            if new:
                notices.send(ctx, "reminder", bookings.person(booking), trip, expires=True)

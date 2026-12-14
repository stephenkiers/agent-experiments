"""What happens because time has passed: offers running out, late places, reminders."""

from . import bookings, clock, wording


def run(ctx):
    for trip in ctx.db.all("SELECT * FROM trips WHERE starts_at > ? AND cancelled = 0", ctx.now):
        bookings.announce(ctx, trip, bookings.settle(ctx, trip))
        _remind(ctx, trip)


def _remind(ctx, trip):
    """One reminder to each person with a place, for each start time the trip has."""
    config = ctx.config
    due = clock.reminder_time(trip["starts_at"], config["reminder_days"],
                              config["reminder_hour"], config["zone"])
    if ctx.now < due:
        return
    for booking in bookings.bookings(ctx, trip["id"], "going"):
        sent = ctx.db.one("SELECT starts_at FROM reminders WHERE trip_id = ? AND member_id = ?",
                          trip["id"], booking["member_id"])
        if sent and sent["starts_at"] == trip["starts_at"]:
            continue
        guest = booking["guest_name"]
        ctx.db.run("INSERT OR REPLACE INTO reminders VALUES (?, ?, ?)",
                   trip["id"], booking["member_id"], trip["starts_at"])
        ctx.mail_member("reminder", booking["member_id"], trip,
                        [wording.phrase("guest", guest=guest)] if guest else [])

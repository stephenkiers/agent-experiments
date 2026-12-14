"""Everything that happens because the clock has reached a time.

Each step records that it has been done in the same transaction that queues the
mail, so a restart neither repeats nor misses it.
"""
from . import bookings
from .clock import reminder_time


def run(ctx, mailer):
    config = ctx.config
    for trip in ctx.all("SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?", ctx.now):
        # Entering the late window can mean places need offering.
        bookings.settle(ctx, mailer, trip["id"])
        _send_reminders(ctx, mailer, trip)
        if ctx.now >= trip["starts_at"] - config.empty_place_alert_hours * 3600:
            _alert_empty_place(ctx, mailer, trip["id"])


def _send_reminders(ctx, mailer, trip):
    config = ctx.config
    due = reminder_time(trip["starts_at"], config.zone, config.reminder_days, config.reminder_hour)
    if ctx.now < due:
        return
    for booking in ctx.all("SELECT * FROM bookings WHERE trip_id = ? AND status = 'going'"
                           " AND reminded = 0", trip["id"]):
        ctx.run("UPDATE bookings SET reminded = 1 WHERE id = ?", booking["id"])
        bookings.tell(ctx, mailer, "reminder", trip, booking["member_id"])


def _alert_empty_place(ctx, mailer, trip_id):
    """Tell the contacts, once, that a place people could have had is still empty."""
    trip = bookings.get_trip(ctx, trip_id)
    free = bookings.free_places(ctx, trip)
    if trip["empty_place_alerted"] or free < 1:
        return
    waiting = len(bookings.bookings_with(ctx, trip_id, "waiting"))
    if not waiting and not trip["place_was_offered"]:
        return  # the trip simply never filled
    ctx.run("UPDATE trips SET empty_place_alerted = 1 WHERE id = ?", trip_id)
    bookings.tell_contacts(ctx, mailer, "empty_place", trip,
                           f"Places free: {free}. People on the waiting list: {waiting}.")

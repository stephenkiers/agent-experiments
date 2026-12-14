"""Work that falls due with time: reminders and empty-place alerts.

`run_due` asks "what should have been sent by now and hasn't been?", so it can be run
as often as we like, and catches up after the server has been off.
"""

from . import bookings, clock, mail, trips
from .clock import HOUR


def run_due(ctx):
    upcoming = ctx.db.execute(
        "SELECT * FROM trips WHERE NOT cancelled AND starts_at > ?", (ctx.now,)
    ).fetchall()
    for trip in upcoming:
        _reminders(ctx, trip)
        _empty_place_alert(ctx, trip)


def _reminders(ctx, trip):
    """To everyone with a place, once; again only if the start time changes."""
    if ctx.now < clock.reminder_time(trip["starts_at"], ctx.config):
        return
    for booking in bookings.on_trip(ctx, trip["id"], "going"):
        if booking["reminded_for"] == trip["starts_at"]:
            continue
        guest = f" with your guest {booking['guest_name']}" if booking["guest_name"] else ""
        mail.about_trip(
            ctx, booking, trip, "reminder", "Reminder",
            f"You have a place on this trip{guest}. If you can't come, please drop out so someone else can.",
        )
        ctx.db.execute("UPDATE bookings SET reminded_for = ? WHERE id = ?", (trip["starts_at"], booking["id"]))


def _empty_place_alert(ctx, trip):
    """Tell the trip's contacts, once, if a place is empty in the last few hours."""
    if trip["alerted"]:
        return
    if ctx.now < trip["starts_at"] - ctx.config.empty_place_alert_hours * HOUR:
        return
    free = bookings.free_places(ctx, trip)
    if free <= 0:
        return
    waiting = len(bookings.on_trip(ctx, trip["id"], "waiting"))
    body = (
        f"There are empty places on a trip that starts soon.\n\nTrip: {trip['title']}\n"
        f"Starts: {clock.in_words(trip['starts_at'], ctx.config.timezone)}\n"
        f"Empty places: {free} of {trip['places']}\nBookings waiting: {waiting}"
    )
    addresses = [m["email"] for m in trips.contacts(ctx, trip["id"])] or [ctx.config.club_contact]
    for address in addresses:
        mail.queue(ctx, address, "empty_place", f"Empty place: {trip['title']}", body)
    ctx.db.execute("UPDATE trips SET alerted = 1 WHERE id = ?", (trip["id"],))

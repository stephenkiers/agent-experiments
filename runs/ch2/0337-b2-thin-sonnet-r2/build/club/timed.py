"""Things that happen because of the time: reminders and empty-place alerts.

`run_due` is safe to call as often as we like; it records what it has sent.
It runs on a short timer and after every change.
"""
from datetime import datetime, time, timedelta

from . import bookings, clock, mail


def reminder_time(config, starts_at):
    local_day = clock.parse(starts_at).astimezone(config.zone).date()
    day = local_day - timedelta(days=config.reminder_days)
    return datetime.combine(day, time(config.reminder_hour), config.zone)


def run_due(ctx):
    upcoming = ctx.db.execute(
        "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?",
        (clock.iso(ctx.now),)).fetchall()
    for trip in upcoming:
        if ctx.now >= reminder_time(ctx.config, trip["starts_at"]):
            _remind(ctx, trip)
        alert_from = (clock.parse(trip["starts_at"])
                      - timedelta(hours=ctx.config.empty_place_alert_hours))
        if not trip["empty_alert_sent"] and ctx.now >= alert_from:
            _alert_if_empty(ctx, trip)


def _remind(ctx, trip):
    for booking in bookings.of_trip(ctx, trip["id"], "going"):
        first_time = ctx.db.execute(
            "INSERT OR IGNORE INTO reminders (trip_id, member_id) VALUES (?, ?)",
            (trip["id"], booking["member_id"])).rowcount
        if first_time:
            guest = f" (with your guest {booking['guest_name']})" if booking["guest_name"] else ""
            mail.about_trip(ctx.db, ctx.config, booking, trip, "reminder", "Reminder",
                            f"This is a reminder that you have a place{guest}. If you cannot "
                            "come, please drop out so someone else can.")


def contact_emails(ctx, trip_id):
    rows = ctx.db.execute(
        "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active = 1 AND m.organiser = 1 ORDER BY m.id",
        (trip_id,)).fetchall()
    return [r["email"] for r in rows] or [ctx.config.club_contact or ctx.first_organiser]


def _alert_if_empty(ctx, trip):
    taken = bookings.places_taken(ctx, trip["id"])
    empty = trip["places"] - taken
    if empty <= 0:
        return
    waiting = len(bookings.of_trip(ctx, trip["id"], "waiting"))
    for email in contact_emails(ctx, trip["id"]):
        mail.send(ctx.db, email, "empty_place", f"Empty places: {trip['title']}",
                  f"{trip['title']}, starting {mail.when(ctx.config, trip['starts_at'])}, "
                  f"has {empty} of {trip['places']} places empty.\n"
                  f"Bookings on the waiting list: {waiting}.\n")
    ctx.db.execute("UPDATE trips SET empty_alert_sent = 1 WHERE id = ?", (trip["id"],))

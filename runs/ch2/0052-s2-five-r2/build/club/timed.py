"""Work that happens because of the time: reminders and empty-place alerts.

`run` is safe to call as often as you like; each thing is recorded when done.
"""
from datetime import datetime, time, timedelta

from . import bookings, members, messages, trips
from .clock import fmt, parse


def reminder_time(app, trip) -> datetime:
    """`reminder_hour` club time, `reminder_days` days before the day of the trip."""
    tz = app.config.tz
    day = parse(trip["starts_at"]).astimezone(tz).date() - timedelta(days=app.config.reminder_days)
    return datetime.combine(day, time(app.config.reminder_hour), tzinfo=tz)


def run(app):
    now = app.clock.now()
    upcoming = app.all("SELECT * FROM trips WHERE NOT cancelled AND starts_at > ?", fmt(now))
    for trip in upcoming:
        _remind(app, trip, now)
        _alert_empty_places(app, trip, now)


def _remind(app, trip, now):
    # Also catches anyone who gets a place after the reminder time has passed.
    if now < reminder_time(app, trip):
        return
    due = [b for b in bookings.of_trip(app, trip["id"], "going") if not b["reminded"]]
    if not due:
        return
    contact_names = [members.short_name(c["name"]) for c in trips.contacts_of(app, trip["id"])]
    for booking in due:
        messages.reminder(app, booking, trip, booking, contact_names)
        app.run("UPDATE bookings SET reminded = 1 WHERE id = ?", booking["id"])


def _alert_empty_places(app, trip, now):
    """Tell the trip's contacts, once, if a place is empty close to the start."""
    notice = timedelta(hours=app.config.empty_place_alert_hours)
    if trip["alerted"] or now < parse(trip["starts_at"]) - notice:
        return
    free = bookings.free_places(app, trip)
    if free <= 0:
        return
    waiting = len(bookings.of_trip(app, trip["id"], "waiting"))
    # If every contact has since left, tell all the organisers.
    recipients = (trips.contacts_of(app, trip["id"])
                  or app.all("SELECT * FROM members WHERE organiser AND active"))
    for member in recipients:
        messages.empty_place(app, member, trip, free, waiting)
    app.run("UPDATE trips SET alerted = 1 WHERE id = ?", trip["id"])

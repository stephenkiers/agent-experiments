"""Work that falls due with time: offers running out, the late window opening,
reminders, and telling organisers about places still empty.

Everything here is safe to run at any moment and any number of times; what has
already been sent is recorded, so restarts and clock jumps repeat nothing.
"""

from . import bookings, notify
from .clock import HOUR, days_before_at


def run_due(app, now):
    for trip in app.store.all(
        "SELECT * FROM trips WHERE starts_at > ? AND NOT cancelled ORDER BY starts_at, id", now
    ):
        bookings.settle(app, trip, now)
        _remind(app, trip, now)
        _alert_empty_places(app, trip, now)


def _remind(app, trip, now):
    """One reminder to each member with a place, at once if they join late."""
    config = app.config
    if now < days_before_at(
        trip["starts_at"], config.reminder_days, config.reminder_hour, config.zone
    ):
        return
    due = app.store.all(
        "SELECT m.*, b.guests FROM bookings b JOIN members m ON m.id = b.member_id"
        " WHERE b.trip_id = ? AND b.going AND NOT EXISTS (SELECT 1 FROM reminders r"
        " WHERE r.trip_id = b.trip_id AND r.member_id = b.member_id AND r.starts_at = ?)"
        " ORDER BY b.id",
        trip["id"], trip["starts_at"],
    )
    for member in due:
        names = bookings.guests(member)
        guests = f"Your guest {' and '.join(names)} has a place too.\n" if names else ""
        notify.tell_about_trip(app, "reminder", member, trip, now, guests=guests)
        app.store.run(
            "INSERT INTO reminders VALUES (?, ?, ?)", trip["id"], member["id"], trip["starts_at"]
        )


def _alert_empty_places(app, trip, now):
    if trip["alerted_for"] == trip["starts_at"]:
        return
    if now < trip["starts_at"] - app.config.empty_place_alert_hours * HOUR:
        return
    free = trip["places"] - bookings.places_taken(app, trip["id"])
    if free > 0:
        notify.tell_contacts(app, "empty_place", trip, now, free=free)
        app.store.run(
            "UPDATE trips SET alerted_for = ? WHERE id = ?", trip["starts_at"], trip["id"]
        )

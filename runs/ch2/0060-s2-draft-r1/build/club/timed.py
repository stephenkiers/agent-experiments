"""Work that falls due as the clock moves: reminders and empty-place alerts.

`run_due` looks only at what is saved and what time it is, so it can be run as
often as liked, and after a restart it catches up on whatever was missed.
"""

from datetime import datetime, time, timedelta

from . import bookings, messages


def reminder_time(config, starts_at):
    """`reminder_hour` club time, `reminder_days` calendar days before the trip."""
    day = datetime.fromtimestamp(starts_at, config.zone).date()
    day -= timedelta(days=config.reminder_days)
    while True:
        due = datetime.combine(day, time(config.reminder_hour), config.zone).timestamp()
        if due < starts_at:
            return due
        day -= timedelta(days=1)  # a same-day reminder must still come before the start


def run_due(tx):
    upcoming = tx.all(
        "SELECT * FROM trips WHERE NOT cancelled AND starts_at > ? ORDER BY starts_at, id", tx.now)
    for trip in upcoming:
        bookings.fill(tx, trip)
        _remind(tx, trip)
        _alert_empty_places(tx, trip)


def _remind(tx, trip):
    if tx.now < reminder_time(tx.config, trip["starts_at"]):
        return
    due = tx.all(
        "SELECT b.*, m.name, m.email FROM bookings b JOIN members m ON m.id = b.member_id"
        " WHERE b.trip_id = ? AND b.going AND m.active AND b.member_id NOT IN"
        " (SELECT member_id FROM reminders WHERE trip_id = b.trip_id) ORDER BY b.id", trip["id"])
    for booking in due:
        messages.reminder(tx, booking, trip, bookings.guests_of(booking))
        tx.run("INSERT INTO reminders (trip_id, member_id) VALUES (?, ?)",
               trip["id"], booking["member_id"])


def _alert_empty_places(tx, trip):
    """Look once, at the alert time, and email the contacts if places are empty.

    Only one alert is ever sent for a trip. A trip that was full when looked at
    is looked at again only if it is moved.
    """
    if trip["alert_sent"] or trip["alert_checked_for"] == trip["starts_at"]:
        return
    if tx.now < trip["starts_at"] - tx.config.empty_place_alert_hours * 3600:
        return
    free = bookings.free_places(tx, trip)
    if free > 0:
        queued = len(bookings.waiting(tx, trip["id"]))
        for address in bookings.contact_addresses(tx, trip["id"]):
            messages.empty_places(tx, address, trip, free, queued)
    tx.run("UPDATE trips SET alert_checked_for = ?, alert_sent = ? WHERE id = ?",
           trip["starts_at"], free > 0, trip["id"])

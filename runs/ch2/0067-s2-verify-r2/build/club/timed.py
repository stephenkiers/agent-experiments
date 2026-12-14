"""Things that happen because of the time: reminders and empty-place emails.

`run_due` can be called as often as liked. What has been sent is recorded in
the database, so nothing goes twice, and anything missed while the server was
stopped goes when it starts again, provided the trip hasn't begun.
"""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from . import bookings, messages


def reminder_time(config, starts_at):
    """`reminder_hour` club time, `reminder_days` calendar days before the trip."""
    zone = ZoneInfo(config["timezone"])
    day = datetime.fromtimestamp(starts_at, zone).date()
    day -= timedelta(days=config["reminder_days"])
    moment = datetime.combine(day, time(config["reminder_hour"]), zone)
    return int(moment.timestamp())


def run_due(tx):
    upcoming = tx.all("SELECT * FROM trips WHERE starts_at > ? AND NOT cancelled", tx.now)
    for trip in upcoming:
        if tx.now >= reminder_time(tx.config, trip["starts_at"]):
            _remind(tx, trip)
        if tx.now >= trip["starts_at"] - tx.config["empty_place_alert_hours"] * 3600:
            _check_empty_places(tx, trip)


def _remind(tx, trip):
    due = tx.all(
        "SELECT members.*, bookings.guest_name FROM bookings "
        "JOIN members ON members.id = bookings.member_id "
        "LEFT JOIN reminders ON reminders.trip_id = bookings.trip_id "
        "  AND reminders.member_id = bookings.member_id "
        "WHERE bookings.trip_id = ? AND status = 'going' AND active "
        "  AND reminders.starts_at IS NOT ?",
        trip["id"], trip["starts_at"],
    )
    for member in due:
        messages.reminder(tx, member, trip, member["guest_name"])
        tx.run("INSERT OR REPLACE INTO reminders (trip_id, member_id, starts_at) "
               "VALUES (?, ?, ?)", trip["id"], member["id"], trip["starts_at"])


def _check_empty_places(tx, trip):
    if trip["alert_sent"] or trip["alert_checked_for"] == trip["starts_at"]:
        return
    free = bookings.free_places(tx, trip)
    if free > 0:
        contacts = tx.all(
            "SELECT email FROM contacts JOIN members ON members.id = member_id "
            "WHERE trip_id = ? AND active AND organiser", trip["id"],
        )
        addresses = [row["email"] for row in contacts] or [tx.config["club_contact"]]
        for address in addresses:
            messages.empty_places(tx, address, trip, free,
                                  len(bookings.waiting(tx, trip["id"])))
    tx.run("UPDATE trips SET alert_checked_for = ?, alert_sent = ? WHERE id = ?",
           trip["starts_at"], free > 0, trip["id"])

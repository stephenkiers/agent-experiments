"""Things that happen at a set time: reminders and the empty-place email.

`run_due` looks at what is due now and has not been done yet, so it is safe to call as
often as we like, and anything missed while the server was off is caught up.
"""
import logging
import time
from datetime import datetime, timedelta
from datetime import time as time_of_day

from . import bookings, clock, mail

INTERVAL_SECONDS = 0.5


def reminder_time(config, starts_at):
    """`reminder_hour` club time, `reminder_days` before the day of the trip."""
    day = starts_at.astimezone(config.timezone).date() - timedelta(days=config.reminder_days)
    return datetime.combine(day, time_of_day(config.reminder_hour), config.timezone)


def run_due(tx):
    upcoming = tx.all("SELECT * FROM trips WHERE NOT cancelled AND starts_at > ?",
                      clock.to_text(tx.now))
    for trip in upcoming:
        starts_at = clock.parse(trip["starts_at"])
        if tx.now >= reminder_time(tx.config, starts_at):
            _send_reminders(tx, trip)
        alert_from = starts_at - timedelta(hours=tx.config.empty_place_alert_hours)
        if tx.now >= alert_from and not trip["empty_alerted"]:
            _check_empty_places(tx, trip)


def _send_reminders(tx, trip):
    for person in bookings.with_members(tx, trip["id"], "going"):
        first = tx.run("INSERT OR IGNORE INTO reminders (trip_id, member_id) VALUES (?, ?)",
                       trip["id"], person["member_id"]).rowcount
        if first:
            mail.reminder(tx, person, trip, person["guest_name"])


def _check_empty_places(tx, trip):
    """Sent once per trip: the first time a place is empty this close to the start."""
    free = bookings.free_places(tx, trip)
    if free <= 0:
        return
    contacts = [row["email"] for row in tx.all(
        "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active AND m.organiser", trip["id"])]
    waiting = len(bookings.with_members(tx, trip["id"], "waiting"))
    for address in contacts or [tx.config.club_contact]:
        mail.empty_places(tx, address, trip, free, waiting)
    tx.run("UPDATE trips SET empty_alerted = 1 WHERE id = ?", trip["id"])


def run_forever(store):
    while True:
        try:
            with store.transaction() as tx:
                run_due(tx)
            store.deliver_mail()
        except Exception:
            logging.exception("timed work failed; will try again")
        time.sleep(INTERVAL_SECONDS)

"""Timed emails: trip reminders and the empty-place alert.

Nothing is scheduled in advance. Each pass asks what is due and not yet sent, so
clock changes, moved trips and restarts need no special handling.
"""

import logging
import threading
from datetime import datetime, time, timedelta

from . import bookings, clock, emails, trips

INTERVAL = 0.5  # seconds; the contract allows 2


def reminder_time(config, starts_at):
    """`reminder_hour` club time, `reminder_days` calendar days before the trip."""
    day = starts_at.astimezone(config.timezone).date() - timedelta(days=config.reminder_days)
    return datetime.combine(day, time(config.reminder_hour), tzinfo=config.timezone)


def run_due(tx):
    upcoming = tx.all(
        "SELECT * FROM trips WHERE NOT cancelled AND starts_at > ?", clock.stamp(tx.now)
    )
    for trip in upcoming:
        _send_reminders(tx, trip)
        _send_empty_place_alert(tx, trip)


def _send_reminders(tx, trip):
    starts_at = clock.parse(trip["starts_at"])
    if tx.now < reminder_time(tx.config, starts_at):
        return
    names = [trips.short_name(c["name"]) for c in trips.contacts(tx, trip["id"])]
    for person in bookings.on_trip(tx, trip["id"]):
        if person["status"] == "going" and person["reminded_for"] != trip["starts_at"]:
            tx.send(
                person["email"],
                emails.reminder(
                    trip["title"], emails.when(tx.config, starts_at), person["guest_name"], names
                ),
            )
            tx.execute(
                "UPDATE bookings SET reminded_for = ? WHERE id = ?",
                trip["starts_at"], person["id"],
            )


def _send_empty_place_alert(tx, trip):
    """Once per start time: at the alert time, or when a place first frees after it."""
    starts_at = clock.parse(trip["starts_at"])
    if trip["alerted_for"] == trip["starts_at"]:
        return
    if tx.now < starts_at - timedelta(hours=tx.config.empty_place_alert_hours):
        return
    people = bookings.on_trip(tx, trip["id"])
    free = trip["places"] - bookings.places_taken(people)
    if free <= 0:
        return
    recipients = trips.contacts(tx, trip["id"]) or tx.all(
        "SELECT * FROM members WHERE organiser AND active"
    )
    waiting = sum(1 for p in people if p["status"] == "waiting")
    message = emails.empty_places(trip["title"], emails.when(tx.config, starts_at), free, waiting)
    for contact in recipients:
        tx.send(contact["email"], message)
    tx.execute("UPDATE trips SET alerted_for = ? WHERE id = ?", trip["starts_at"], trip["id"])


def start(database):
    """Run in the background until the returned event is set."""
    stop = threading.Event()

    def loop():
        while not stop.is_set():
            try:
                with database.transaction() as tx:
                    run_due(tx)
            except Exception:
                logging.exception("Timed work failed; will try again")
            stop.wait(INTERVAL)

    threading.Thread(target=loop, name="scheduler", daemon=True).start()
    return stop

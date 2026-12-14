"""One reminder to each person with a place. People waiting get none.

It is due at `reminder_hour` local time, `reminder_days` before the trip.
Someone who gets a place after that is reminded straight away.
"""
from . import clock, emails, roster


def due_at(tx, trip):
    config = tx.config
    return clock.local_time_before(trip["starts_at"], config.reminder_days,
                                   config.reminder_hour, config.zone)


def reschedule(tx, trip):
    """After a new date: remind again if the new reminder time is still to come.
    If it has passed, the email about the change has just told them."""
    if tx.now < due_at(tx, trip):
        tx.run("UPDATE signups SET reminded = 0 WHERE trip_id = ?", trip["id"])


def send_due(tx):
    waiting_to_send = tx.all(
        "SELECT DISTINCT t.* FROM trips t JOIN signups s ON s.trip_id = t.id "
        "WHERE t.cancelled = 0 AND t.starts_at > ? AND s.status = 'going' AND s.reminded = 0",
        tx.now)
    for trip in waiting_to_send:
        if tx.now < due_at(tx, trip):
            continue
        unreminded = tx.all(
            "SELECT m.* FROM signups s JOIN members m ON m.id = s.member_id "
            "WHERE s.trip_id = ? AND s.status = 'going' AND s.reminded = 0 ORDER BY s.seq",
            trip["id"])
        for member in unreminded:
            emails.reminder(tx, member, trip)
            tx.run("UPDATE signups SET reminded = 1 WHERE trip_id = ? AND member_id = ?",
                   trip["id"], member["id"])

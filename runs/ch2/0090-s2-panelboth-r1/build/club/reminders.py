"""One reminder per booked member per start time, sent once even across restarts.

"Sent" is recorded in the same transaction that queues the email, so anything due and
not yet recorded (after downtime, or a late booking) simply goes on the next pass.
"""
from datetime import datetime, time, timedelta

from . import clock, notices


def due_at(settings, starts_at):
    start = clock.parse(starts_at)
    day = start.astimezone(settings.timezone).date() - timedelta(days=settings.reminder_days)
    due = datetime.combine(day, time(settings.reminder_hour), tzinfo=settings.timezone)
    while due >= start:  # e.g. reminder_days 0 and a start before reminder_hour
        due -= timedelta(days=1)
    return due


def send_due(tx):
    waiting = tx.all(
        "SELECT t.*, b.member_id, b.guest_name FROM bookings b JOIN trips t ON t.id = b.trip_id"
        " WHERE b.status = 'going' AND t.cancelled = 0 AND t.starts_at > ?"
        " AND NOT EXISTS (SELECT 1 FROM reminders r WHERE r.trip_id = t.id"
        " AND r.member_id = b.member_id) ORDER BY t.starts_at, b.id", tx.now)
    for row in waiting:
        if tx.time >= due_at(tx.settings, row["starts_at"]):
            tx.run("INSERT INTO reminders (trip_id, member_id) VALUES (?, ?)",
                   row["id"], row["member_id"])
            notices.tell_member(tx, "reminder", row, row["member_id"],
                                guest_name=row["guest_name"] or "")

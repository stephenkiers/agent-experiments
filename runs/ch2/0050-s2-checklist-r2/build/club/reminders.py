"""Reminders before a trip.

`send_due` is safe to call at any time.  It sends to everyone who has a place,
whose reminder time has come, and who has not had one for this start time.  That
covers people who get a place late, trips that are moved, and time the server
was not running.
"""

from datetime import datetime, time, timedelta

from . import clock, messages


def due_at(config, starts_at):
    """When the reminder for a trip starting at `starts_at` should go."""
    day = starts_at.astimezone(config.zone).date() - timedelta(days=config.reminder_days)
    hour = time(config.reminder_hour)
    due = datetime.combine(day, hour, tzinfo=config.zone)
    if due >= starts_at:  # only with reminder_days 0 and an early start
        due = datetime.combine(day - timedelta(days=1), hour, tzinfo=config.zone)
    return due


def send_due(work):
    rows = work.all(
        "SELECT b.id AS booking_id, b.trip_id, b.member_id, b.guest_name "
        "FROM bookings b "
        "JOIN trips t ON t.id = b.trip_id JOIN members m ON m.id = b.member_id "
        "WHERE b.status = 'going' AND m.active AND NOT t.cancelled "
        "AND t.starts_at > ? AND b.reminded_for IS NOT t.starts_at "
        "ORDER BY b.id", clock.stored(work.now))
    for row in rows:
        trip = work.one("SELECT * FROM trips WHERE id = ?", row["trip_id"])
        if work.now < due_at(work.config, clock.from_stored(trip["starts_at"])):
            continue
        member = work.one("SELECT * FROM members WHERE id = ?", row["member_id"])
        messages.reminder(work, member, trip, row["guest_name"])
        work.run("UPDATE bookings SET reminded_for = ? WHERE id = ?",
                 trip["starts_at"], row["booking_id"])

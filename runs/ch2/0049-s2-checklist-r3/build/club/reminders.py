"""The reminder before a trip: only for people with a place, once per start time."""
from datetime import datetime, time, timedelta

from . import clock, mail


def due_at(config, starts_at):
    """`reminder_hour` club time, `reminder_days` days before the trip."""
    day = starts_at.astimezone(config.zone).date() - timedelta(days=config.reminder_days)
    due = datetime.combine(day, time(config.reminder_hour), config.zone).astimezone(clock.UTC)
    # With reminder_days = 0 an early trip would otherwise start before its reminder.
    return min(due, starts_at - timedelta(hours=1))


def send_due(tx):
    """Also covers people who got their place after the reminder time."""
    unsent = tx.all(
        "SELECT b.id AS booking_id, b.guest_name, b.member_id, t.* FROM bookings b "
        "JOIN trips t ON t.id = b.trip_id "
        "WHERE b.status = 'going' AND NOT t.cancelled AND t.starts_at > ? "
        "AND b.reminded_for IS NOT t.starts_at ORDER BY b.id", clock.stamp(tx.now))
    for row in unsent:
        if tx.now < due_at(tx.config, clock.parse(row["starts_at"])):
            continue
        member = tx.one("SELECT * FROM members WHERE id = ?", row["member_id"])
        mail.reminder(tx, member, row, row["guest_name"])
        tx.run("UPDATE bookings SET reminded_for = ? WHERE id = ?", row["starts_at"], row["booking_id"])

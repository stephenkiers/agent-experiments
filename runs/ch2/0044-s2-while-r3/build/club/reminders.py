"""Reminders, sent at `reminder_hour` club time, `reminder_days` before a trip.

Anyone who gets a place after that is reminded straight away. A change of date
or time earns a new reminder.
"""

from datetime import datetime, time, timedelta

from . import mail
from .settings import format_time, parse_time


def reminder_time(starts_at, config):
    day = starts_at.astimezone(config.timezone).date() - timedelta(days=config.reminder_days)
    due = datetime.combine(day, time(config.reminder_hour), tzinfo=config.timezone)
    if due >= starts_at:  # only possible with reminder_days = 0 and an early start
        due -= timedelta(days=1)
    return due


def send_due(app):
    rows = app.db.execute(
        "SELECT b.id, b.guest_name, m.name, m.email, t.title, t.starts_at "
        "FROM bookings b JOIN trips t ON t.id = b.trip_id JOIN members m ON m.id = b.member_id "
        "WHERE b.status = 'going' AND NOT t.cancelled AND t.starts_at > ? "
        "AND b.reminded_for IS NOT t.starts_at ORDER BY b.id",
        (format_time(app.now),),
    ).fetchall()
    for row in rows:
        starts_at = parse_time(row["starts_at"])
        if app.now < reminder_time(starts_at, app.config):
            continue
        guest = f"\nYour guest {row['guest_name']} is booked too." if row["guest_name"] else ""
        mail.queue(
            app.db, row["email"], "reminder", f"Reminder: {row['title']}",
            f"Hello {row['name']},\n\nYou have a place on {row['title']}, starting "
            f"{mail.when(starts_at, app.config.timezone)}.{guest}\n\n"
            "If you can't come, please drop out so someone else can.",
        )
        app.db.execute(
            "UPDATE bookings SET reminded_for = ? WHERE id = ?", (row["starts_at"], row["id"])
        )

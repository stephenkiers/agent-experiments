"""One reminder before each trip to everyone with a place.

It is due `reminder_days` before the day of the trip, at `reminder_hour` club
time. The job below sends to whoever has a place once that moment has passed, so
a late sign-up or promotion is reminded at once, and one missed while the server
was down goes at the next start.

The `reminders` table holds the start time each member was last reminded of. It
outlives the booking, so rejoining gets no repeat, while a new start time no
longer matches and gets a fresh reminder. It is written in the same transaction
that queues the mail, so there is never one without the other.
"""

from datetime import datetime, time, timedelta

from . import trips
from .clock import iso, parse_time


def due_at(starts_at, config):
    """When the reminder for a trip starting at `starts_at` (stored form) is due."""
    day = parse_time(starts_at).astimezone(config.zone).date()
    return datetime.combine(day - timedelta(days=config.reminder_days),
                            time(config.reminder_hour), tzinfo=config.zone)


def job(app):
    """The scheduler job; see scheduler.py."""
    def send_reminders(conn, now):
        coming = conn.execute(
            "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?"
            " ORDER BY starts_at, id", (iso(now),)).fetchall()
        for trip in coming:
            if now >= due_at(trip["starts_at"], app.config):
                _remind(app, conn, trip)
    return send_reminders


def _remind(app, conn, trip):
    owed = conn.execute(
        "SELECT b.member_id, m.name, m.email FROM bookings b"
        " JOIN members m ON m.id = b.member_id"
        " LEFT JOIN reminders r ON r.trip_id = b.trip_id AND r.member_id = b.member_id"
        " WHERE b.trip_id = ? AND b.status = 'going' AND m.active = 1"
        " AND r.starts_at IS NOT ? ORDER BY b.id",
        (trip["id"], trip["starts_at"])).fetchall()
    if not owed:
        return
    values = trips.mail_values(app.config, trip)
    replies = trips.reply_to(conn, app.config, trip["id"])
    for person in owed:
        app.mailer.queue(
            conn, person["email"], "reminder", {**values, "name": person["name"]},
            reply_to=replies, expires_at=parse_time(trip["starts_at"]),
            trip_id=trip["id"], member_id=person["member_id"])
        conn.execute(
            "INSERT OR REPLACE INTO reminders (trip_id, member_id, starts_at)"
            " VALUES (?, ?, ?)", (trip["id"], person["member_id"], trip["starts_at"]))


def withdraw(conn, trip_id, member_id=None):
    """Stop unsent reminders and offers that are no longer true: call when a trip
    is cancelled or moved, or (with member_id) when someone leaves it.

    A reminder stopped this way was never received, so it is forgotten and can be
    sent later. Mail that had already failed stays on the failure list.
    """
    where = "trip_id = ? AND gave_up = 0 AND kind IN ('reminder', 'offer')"
    args = [trip_id]
    if member_id is not None:
        where += " AND member_id = ?"
        args.append(member_id)
    conn.execute(
        "DELETE FROM reminders WHERE (trip_id, member_id) IN"
        f" (SELECT trip_id, member_id FROM mail WHERE kind = 'reminder' AND {where})",
        args)
    conn.execute(f"DELETE FROM mail WHERE attempts = 0 AND {where}", args)
    conn.execute(f"UPDATE mail SET gave_up = 1 WHERE {where}", args)

"""One reminder before each trip, to everyone with a place."""

from datetime import datetime, time, timedelta, timezone

from . import clock, notices


def due_at(app, trip):
    """reminder_hour, club time, reminder_days before the day of the trip."""
    zone = app.config.zone
    day = clock.parse(trip["starts_at"]).astimezone(zone).date()
    day -= timedelta(days=app.config["reminder_days"])
    due = datetime.combine(day, time(app.config["reminder_hour"]), tzinfo=zone)
    return due.astimezone(timezone.utc)


def send_due(app, tx, trip_id=None):
    """Queue any reminder that is due and has not been sent.

    Run after every change and regularly by the timer, so that late sign-ups are
    reminded at once and a restarted server catches up.
    """
    now = app.clock.now()
    trips = tx.execute(
        "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?1"
        " AND (?2 IS NULL OR id = ?2)",
        (clock.iso(now), trip_id),
    ).fetchall()
    for trip in trips:
        if now < due_at(app, trip):
            continue
        rows = tx.execute(
            "SELECT b.member_id FROM bookings b JOIN members m ON m.id = b.member_id"
            " WHERE b.trip_id = ? AND b.status = 'going' AND b.reminded = 0 AND m.active = 1",
            (trip["id"],),
        ).fetchall()
        for row in rows:
            notices.to_booking(app, tx, "reminder", trip, row["member_id"])
            tx.execute("UPDATE bookings SET reminded = 1 WHERE trip_id = ? AND member_id = ?",
                       (trip["id"], row["member_id"]))

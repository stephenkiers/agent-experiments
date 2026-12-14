"""The reminder sent to everyone with a place, shortly before a trip."""
from . import messages, trips

LEAD_SECONDS = 24 * 60 * 60


def send_due(conn, now):
    """Queue any reminders now owed.

    Safe to call as often as you like. Each person is reminded once for each
    start time, including people who get a place inside the last 24 hours.
    """
    due = conn.execute(
        "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ? AND starts_at <= ?",
        (now, now + LEAD_SECONDS)).fetchall()
    for trip in due:
        for person in trips.queue_for(conn, trip["id"])[:trip["places"]]:
            if person["reminded_for"] != trip["starts_at"]:
                messages.reminder(conn, person, trip)
                conn.execute("UPDATE signups SET reminded_for = ? WHERE id = ?",
                             (trip["starts_at"], person["signup_id"]))

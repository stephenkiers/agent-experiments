"""The reminder before a trip: one for each person with a place.

It is due at reminder_hour (club time), reminder_days before the day of the trip.
A job is scheduled for everyone who gets a place; if that time has passed it runs
at once. The job checks again that the person still has a place on a trip that is
still to come, so dropping out needs no unscheduling.

The `reminders` table remembers who has had one, so a restart or a rejoin sends no
second copy. It is cleared when the start time changes. A reminder withdrawn
before it was sent is forgotten, so it can be sent later.
"""
from datetime import datetime, time, timedelta, timezone

from . import jobs, mail, trips
from .clock import parse_iso, to_iso

JOB = "reminder"
DROPOUT_INSTRUCTIONS = (
    "If you can no longer come, please drop out so that someone else can have your place: "
    "log in to the club's trip bookings, open this trip and choose to drop out. "
    "If you cannot do that, reply to this email and an organiser will do it for you.")


def mail_label(trip_id, member_id):
    """The `about` label on reminder emails, so unsent ones can be withdrawn."""
    return f"reminder:{trip_id}:{member_id}"


def due_at(starts_at, config):
    day = parse_iso(starts_at).astimezone(config.timezone).date() - timedelta(days=config.reminder_days)
    return datetime.combine(day, time(config.reminder_hour), config.timezone).astimezone(timezone.utc)


def schedule(db, config, trip_id, member_id):
    trip = trips.find(db, trip_id)
    jobs.schedule(db, JOB, f"{trip_id}:{member_id}", due_at(trip["starts_at"], config),
                  {"trip_id": trip_id, "member_id": member_id})


def schedule_all(db, config, now):
    """At start-up: picks up imported bookings and changed reminder settings."""
    for row in db.execute(
            "SELECT bookings.trip_id, bookings.member_id FROM bookings "
            "JOIN trips ON trips.id = bookings.trip_id "
            "WHERE status = 'going' AND cancelled = 0 AND starts_at > ?", (to_iso(now),)).fetchall():
        schedule(db, config, row["trip_id"], row["member_id"])


def withdraw(db, trip_id, member_id):
    """Drop an unsent reminder that no longer applies."""
    if mail.withdraw(db, mail_label(trip_id, member_id)):
        db.execute("DELETE FROM reminders WHERE trip_id = ? AND member_id = ?", (trip_id, member_id))


def withdraw_trip(db, trip_id):
    for booking in trips.bookings(db, trip_id):
        withdraw(db, trip_id, booking["member_id"])


def start_time_changed(db, config, trip_id):
    """Everyone with a place is due a fresh reminder for the new time."""
    withdraw_trip(db, trip_id)
    db.execute("DELETE FROM reminders WHERE trip_id = ?", (trip_id,))
    for booking in trips.bookings(db, trip_id):
        if booking["status"] == "going":
            schedule(db, config, trip_id, booking["member_id"])


def send(app, db, payload, now):
    """The job handler."""
    trip_id, member_id = payload["trip_id"], payload["member_id"]
    trip = trips.find(db, trip_id)
    booking = trips.booking_of(trips.bookings(db, trip_id), member_id)
    if (trip["cancelled"] or trips.has_started(trip, now)
            or booking is None or booking["status"] != "going" or not booking["active"]):
        return
    if not db.execute("INSERT OR IGNORE INTO reminders (trip_id, member_id) VALUES (?, ?)",
                      (trip_id, member_id)).rowcount:
        return  # had it already
    starts_at = parse_iso(trip["starts_at"])
    app.mailer.queue(
        db, "reminder", booking["email"],
        {"name": booking["name"], "title": trip["title"], "starts_at": starts_at,
         "dropout_instructions": DROPOUT_INSTRUCTIONS},
        reply_to=trips.reply_to(db, app.config, trip_id), expires_at=starts_at,
        about=mail_label(trip_id, member_id))

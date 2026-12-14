"""The mail queue.

Mail is queued inside the same transaction as the change it reports, and sent
afterwards. So a mail outage never loses a sign-up, and a restart never loses
(or repeats) an email.
"""
import datetime as dt
import json
import logging

from . import clock

TIME_LIMITED = ("reminder", "place_offer")  # pointless once the moment has passed


def queue(app, kind, recipient, values, reply_to=None, trip_id=None,
          member_id=None, about_id=None):
    values = {"club": app.config.club_name, "site": app.config.site_url, **values}
    subject, body = app.templates.render(kind, values)
    now = clock.iso(app.clock.now())
    app.db.insert("mail", kind=kind, recipient=recipient, subject=subject, body=body,
                  reply_to=json.dumps(reply_to or []), trip_id=trip_id, member_id=member_id,
                  about_id=about_id, created_at=now, next_attempt_at=now)


def drop_out_of_date(app):
    """Forget unsent reminders and offers that would now mislead."""
    now = clock.iso(app.clock.now())
    app.db.run(f"""
        DELETE FROM mail WHERE kind IN {TIME_LIMITED} AND NOT EXISTS (
            SELECT 1 FROM trips t JOIN bookings b ON b.trip_id = t.id
            WHERE t.id = mail.trip_id AND b.member_id = mail.member_id
              AND t.cancelled = 0 AND t.starts_at > ?
              AND ((mail.kind = 'reminder' AND b.status = 'going')
                OR (mail.kind = 'place_offer' AND b.status = 'waiting' AND t.places > (
                    SELECT COALESCE(SUM(1 + json_array_length(guests)), 0) FROM bookings
                    WHERE trip_id = t.id AND status = 'going'))))""", now)


def deliver(app):
    """Try to send everything that is due. The database is not locked while sending."""
    with app.db.transaction():
        drop_out_of_date(app)
        due = app.db.all("SELECT * FROM mail WHERE gave_up = 0 AND next_attempt_at <= ? "
                         "ORDER BY id", clock.iso(app.clock.now()))
        instance = app.db.instance()
    for row in due:
        message = {"to": row["recipient"], "subject": row["subject"], "body": row["body"],
                   "kind": row["kind"]}
        if json.loads(row["reply_to"]):
            message["reply_to"] = json.loads(row["reply_to"])
        try:
            app.sender.send(message, f"{instance}-{row['id']:08d}")
        except Exception as problem:  # any sender failure means "try again later"
            logging.error("Could not send mail %s (%s): %s", row["id"], row["kind"], problem)
            with app.db.transaction():
                _failed(app, row, str(problem) or type(problem).__name__)
        else:
            with app.db.transaction():
                app.db.run("DELETE FROM mail WHERE id = ?", row["id"])


def _failed(app, row, error):
    now = app.clock.now()
    deadline = clock.parse(row["created_at"]) + dt.timedelta(hours=app.config.mail_retry_hours)
    attempts = row["attempts"] + 1
    wait = dt.timedelta(seconds=min(60 * 2 ** min(attempts - 1, 10), 3600))
    app.db.run("UPDATE mail SET attempts = ?, last_error = ?, next_attempt_at = ?, gave_up = ? "
               "WHERE id = ?", attempts, error, clock.iso(min(now + wait, deadline)),
               int(now >= deadline), row["id"])


def failures(app):
    """Mail that has failed at least once and has not since been sent."""
    drop_out_of_date(app)
    return [{
        "id": row["id"],
        "to": row["recipient"],
        "subject": row["subject"],
        "kind": row["kind"],
        # Never show a login link: it would let the reader log in as that member.
        "body": None if row["kind"] == "login" else row["body"],
        "created_at": row["created_at"],
        "attempts": row["attempts"],
        "error": row["last_error"],
        "retrying": not row["gave_up"],
    } for row in app.db.all("SELECT * FROM mail WHERE attempts > 0 ORDER BY id")]

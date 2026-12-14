"""Queueing and delivering mail.

Mail is queued in the same transaction as the change it reports, then delivered
by the worker thread. A mail service that is down never undoes a sign-up.

MAIL_SENDER chooses how mail leaves: "outbox" (the default) writes files, or
"some_module:SomeClass" loads another sender. A sender is created with the data
folder and has send(message), which raises if the message could not be sent.
"""
import importlib
import json
import logging
import os
import uuid

from . import clock
from .db import insert


class OutboxSender:
    def __init__(self, data_dir):
        self.folder = os.path.join(data_dir, "outbox")

    def send(self, message):
        os.makedirs(self.folder, exist_ok=True)
        # The name comes from the message, so sending it again after a crash
        # replaces the file instead of making a second copy.
        path = os.path.join(self.folder, message["id"] + ".json")
        content = {key: value for key, value in message.items() if key != "id"}
        with open(path + ".tmp", "w", encoding="utf-8") as handle:
            json.dump(content, handle, ensure_ascii=False, indent=2)
        os.replace(path + ".tmp", path)


def make_sender(name, data_dir):
    if name == "outbox":
        return OutboxSender(data_dir)
    module, _, cls = name.partition(":")
    return getattr(importlib.import_module(module), cls)(data_dir)


def queue(app, conn, kind, recipient, fields, reply_to=None, member_id=None, trip=None):
    subject, body = app.wording.render(kind, fields)
    now = app.clock.now()
    insert(conn, "mail", uid=uuid.uuid4().hex[:8], kind=kind, recipient=recipient,
           subject=subject, body=body,
           reply_to=json.dumps(reply_to) if reply_to else None, member_id=member_id,
           trip_id=trip["id"] if trip else None,
           trip_starts_at=trip["starts_at"] if trip else None,
           created_at=now, attempts=0, last_error="", next_attempt=now, gave_up=0)


def _obsolete(conn, row, now):
    """Why a waiting mail should no longer go, or None. Only some can go stale."""
    if row["kind"] not in ("reminder", "place_free"):
        return None
    trip = conn.execute("SELECT * FROM trips WHERE id = ?", (row["trip_id"],)).fetchone()
    if trip["cancelled"]:
        return "the trip was cancelled"
    if trip["starts_at"] <= now:
        return "the trip had started"
    if not row["attempts"]:
        return None
    booking = conn.execute("SELECT status FROM bookings WHERE trip_id = ? AND member_id = ?",
                           (row["trip_id"], row["member_id"])).fetchone()
    wanted = "going" if row["kind"] == "reminder" else "waiting"
    if not booking or booking["status"] != wanted or trip["starts_at"] != row["trip_starts_at"]:
        return "no longer applies"
    return None


def deliver_due(app):
    """Send everything that is due. Called only by the worker thread."""
    now = app.clock.now()
    with app.db.transaction() as conn:
        due = []
        rows = conn.execute("SELECT * FROM mail WHERE gave_up = 0 AND next_attempt <= ? "
                            "ORDER BY id", (now,)).fetchall()
        for row in rows:
            reason = _obsolete(conn, row, now)
            if reason is None:
                due.append(row)
                continue
            if row["kind"] == "reminder":
                # Forget it was issued, so someone who books again is reminded.
                conn.execute("DELETE FROM reminders WHERE trip_id = ? AND member_id = ? "
                             "AND starts_at = ?",
                             (row["trip_id"], row["member_id"], row["trip_starts_at"]))
            if row["attempts"]:  # it has failed before, so keep it on the list
                conn.execute("UPDATE mail SET gave_up = 1, last_error = ? WHERE id = ?",
                             (f"Not sent: {reason}", row["id"]))
            else:
                conn.execute("DELETE FROM mail WHERE id = ?", (row["id"],))

    for row in due:  # outside the lock: a slow mail service must not stall requests
        message = {"id": f"{row['id']:08d}-{row['uid']}", "to": row["recipient"],
                   "subject": row["subject"], "body": row["body"], "kind": row["kind"]}
        if row["reply_to"]:
            message["reply_to"] = json.loads(row["reply_to"])
        try:
            app.sender.send(message)
            error = None
        except Exception as failure:
            logging.error("Mail %s (%s) not sent: %s", row["id"], row["kind"], failure)
            error = str(failure) or type(failure).__name__
        with app.db.transaction() as conn:
            if error is None:
                conn.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
                continue
            last = clock.plus(row["created_at"], hours=app.settings.mail_retry_hours)
            conn.execute(
                "UPDATE mail SET attempts = attempts + 1, last_error = ?, next_attempt = ?, "
                "gave_up = ? WHERE id = ?",
                (error, clock.plus(now, minutes=app.settings.mail_retry_minutes),
                 int(now >= last), row["id"]))


def failures(app, conn):
    rows = conn.execute("SELECT * FROM mail WHERE attempts > 0 ORDER BY id")
    return [{"id": row["id"], "to": row["recipient"], "kind": row["kind"],
             "subject": row["subject"], "created_at": row["created_at"],
             "created_at_local": app.settings.short(row["created_at"]),
             "attempts": row["attempts"], "error": row["last_error"],
             "will_retry": not row["gave_up"]} for row in rows]

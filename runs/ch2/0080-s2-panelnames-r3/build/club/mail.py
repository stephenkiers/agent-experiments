"""Sending mail.

Mail is first saved in the database, in the same transaction as the change it reports, and a
background thread then hands it to the sender. So a broken mail service never undoes a booking,
and nothing waiting to go is lost by a restart.
"""
import importlib
import json
import logging
import os
import secrets
import threading

from . import templates
from .clock import to_iso

WAIT_FOR_SEND_SECONDS = 1.0


class OutboxSender:
    """The default: one JSON file per email in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.outbox = os.path.join(data_dir, "outbox")
        os.makedirs(self.outbox, exist_ok=True)

    def send(self, message, file_key):
        temp = os.path.join(self.data_dir, f".{file_key}.tmp")
        with open(temp, "w", encoding="utf-8") as f:
            json.dump(message, f, ensure_ascii=False, indent=2)
        # The name is fixed per email, so sending again after a crash cannot make a second copy.
        os.replace(temp, os.path.join(self.outbox, f"{file_key}.json"))


class ModuleSender:
    """MAIL_SENDER=some.module: that module's send(message) does the sending and raises on failure."""

    def __init__(self, name):
        self.function = importlib.import_module(name).send
        if not callable(self.function):
            raise TypeError(f"{name}.send is not a function")

    def send(self, message, file_key):
        self.function(message)


class Mailer:
    def __init__(self, db, config, clock, sender):
        self.db, self.config, self.clock, self.sender = db, config, clock, sender
        self.wake_up = threading.Event()
        self.attempted = threading.Condition()

    # -- queueing (call inside a database transaction) --

    def queue(self, kind, recipient, values, reply_to, member_id=None, trip=None):
        subject, body = templates.render(kind, values)
        self.db.run(
            "INSERT INTO mail (file_key, recipient, subject, body, kind, reply_to, member_id, trip_id,"
            " trip_starts_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            secrets.token_hex(8), recipient, subject, body, kind, json.dumps(reply_to), member_id,
            trip["id"] if trip else None, trip["starts_at"] if trip else None)

    # -- delivery --

    def wake(self, wait):
        """Send what is queued now; if `wait`, give it a moment so the reply follows the mail."""
        with self.db.lock:
            last = self.db.one("SELECT MAX(id) FROM mail WHERE status = 'queued'")[0]
        if last is None:
            return
        self.wake_up.set()
        if wait:
            def done():
                with self.db.lock:
                    return not self.db.one("SELECT 1 FROM mail WHERE status = 'queued' AND id <= ?", last)
            with self.attempted:
                self.attempted.wait_for(done, WAIT_FOR_SEND_SECONDS)

    def run_forever(self, stop):
        while not stop.is_set():
            self.wake_up.wait(0.25)
            self.wake_up.clear()
            try:
                self.send_due()
            except Exception:
                logging.exception("Mail delivery failed")

    def send_due(self):
        with self.db.lock:
            due = self.db.all(
                "SELECT id FROM mail WHERE status = 'queued' OR (status = 'retrying' AND next_try_at <= ?)"
                " ORDER BY status = 'retrying', id", self.clock.now())
        for row in due:
            self._attempt(row["id"])
            with self.attempted:
                self.attempted.notify_all()

    def _attempt(self, mail_id):
        with self.db.transaction():
            mail = self.db.one("SELECT * FROM mail WHERE id = ?", mail_id)
            if self._out_of_date(mail):
                self.db.run("UPDATE mail SET status = ? WHERE id = ?",
                            "failed" if mail["attempts"] else "dropped", mail_id)
                if mail["kind"] == "reminder":
                    # It never went, so if they get a place again they are still owed one. After a
                    # change of time the record belongs to the new time's reminder: leave it alone.
                    self.db.run("DELETE FROM reminders WHERE trip_id = ? AND member_id = ? AND EXISTS"
                                " (SELECT 1 FROM trips WHERE id = ? AND starts_at = ?)",
                                mail["trip_id"], mail["member_id"], mail["trip_id"], mail["trip_starts_at"])
                return
        message = {"to": mail["recipient"], "subject": mail["subject"], "body": mail["body"],
                   "kind": mail["kind"], "reply_to": json.loads(mail["reply_to"])}
        error = None
        try:
            # Outside the lock: a slow mail service must not hold up bookings.
            self.sender.send(message, f"{mail['id']:08d}-{mail['file_key']}")
        except Exception as e:
            error = f"{type(e).__name__}: {e}"
            logging.error("Could not send mail %s (%s): %s", mail_id, mail["kind"], error)
        with self.db.transaction():
            self._record(mail, error)

    def _record(self, mail, error):
        now = self.clock.now()
        if error is None:
            # Login links are not kept once sent.
            self.db.run("UPDATE mail SET status = 'sent', attempts = attempts + 1, last_tried_at = ?,"
                        " body = CASE kind WHEN 'login' THEN '' ELSE body END WHERE id = ?", now, mail["id"])
            return
        first = mail["first_failed_at"] if mail["first_failed_at"] is not None else now
        next_try = now + self.config.mail_retry_minutes * 60
        status = "retrying" if next_try <= first + self.config.mail_retry_hours * 3600 else "failed"
        self.db.run("UPDATE mail SET status = ?, attempts = attempts + 1, first_failed_at = ?,"
                    " last_tried_at = ?, next_try_at = ?, error = ? WHERE id = ?",
                    status, first, now, next_try, error, mail["id"])

    def _out_of_date(self, mail):
        """Would sending this now mislead someone?"""
        if mail["member_id"] is not None and not self.db.one(
                "SELECT 1 FROM members WHERE id = ? AND active", mail["member_id"]):
            return True
        if mail["kind"] not in ("reminder", "offer", "time_changed"):
            return False
        trip = self.db.one("SELECT * FROM trips WHERE id = ?", mail["trip_id"])
        if trip["cancelled"] or trip["starts_at"] != mail["trip_starts_at"] or trip["starts_at"] <= self.clock.now():
            return True
        if mail["kind"] == "time_changed":
            return False
        wanted = "going" if mail["kind"] == "reminder" else "waiting"
        signup = self.db.one("SELECT status FROM signups WHERE trip_id = ? AND member_id = ?",
                             mail["trip_id"], mail["member_id"])
        return not signup or signup["status"] != wanted

    def failures(self):
        rows = self.db.all("SELECT * FROM mail WHERE status IN ('retrying', 'failed')"
                           " AND attempts > 0 ORDER BY id")
        return [{"id": m["id"], "to": m["recipient"], "subject": m["subject"], "kind": m["kind"],
                 "first_failed_at": to_iso(m["first_failed_at"]), "last_tried_at": to_iso(m["last_tried_at"]),
                 "attempts": m["attempts"], "error": m["error"], "retrying": m["status"] == "retrying"}
                for m in rows]

"""Queueing and sending mail.

Mail is queued in the same transaction as the change it reports, then sent. A
failure to send never undoes the change: the mail stays queued and is retried.
"""
import importlib
import json
import logging
import os
import threading
import uuid
from datetime import timedelta

from . import clock

RETRY_MINUTES = (1, 2, 5, 10, 30, 60)


class Outbox:
    """The default sender: one JSON file per email in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.folder = os.path.join(data_dir, "outbox")
        os.makedirs(self.folder, exist_ok=True)

    def send(self, message, name):
        # The name is fixed per email, so sending again after a crash overwrites
        # the same file instead of making a second one.
        temporary = os.path.join(self.folder, f".{name}.tmp")
        with open(temporary, "w", encoding="utf-8") as f:
            json.dump(message, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary, os.path.join(self.folder, f"{name}.json"))


class Plugin:
    """MAIL_SENDER: any importable module with a send(message) function."""

    def __init__(self, module_name):
        self.module = importlib.import_module(module_name)
        if not callable(getattr(self.module, "send", None)):
            raise ValueError(f"module {module_name!r} has no send(message) function")

    def send(self, message, name):
        self.module.send(message)


class Mailer:
    def __init__(self, db, now, retry_hours, data_dir, sender_module=None):
        self.db = db
        self.now = now
        self.retry_hours = retry_hours
        self.sender = Plugin(sender_module) if sender_module else Outbox(data_dir)
        # A plugged-in sender may be slow, so requests do not wait for it.
        self.immediate = not sender_module
        self._sending = threading.Lock()
        self.wake = threading.Event()

    def queue(self, to, subject, body, kind, reply_to=None,
              member_id=None, trip_id=None, time_version=None):
        now = clock.stamp(self.now())
        self.db.insert("mail", uid=uuid.uuid4().hex, to_addr=to, subject=subject, body=body,
                       kind=kind, reply_to=json.dumps(reply_to) if reply_to else None,
                       member_id=member_id, trip_id=trip_id, time_version=time_version,
                       created_at=now, next_attempt=now)

    def after_change(self):
        if self.immediate:
            self.send_due()
        else:
            self.wake.set()

    def send_due(self):
        with self._sending:
            with self.db.lock:
                due = self.db.all(
                    "SELECT id FROM mail WHERE gave_up = 0 AND next_attempt <= ? ORDER BY id",
                    clock.stamp(self.now()))
            for row in due:
                self._send_one(row["id"])

    def _send_one(self, mail_id):
        with self.db.transaction():
            mail = self.db.one("SELECT * FROM mail WHERE id = ? AND gave_up = 0", mail_id)
            if mail is None:
                return
            obsolete = self._obsolete(mail)
            if obsolete:
                if mail["attempts"]:
                    self.db.run("UPDATE mail SET gave_up = 1 WHERE id = ?", mail_id)
                else:
                    self.db.run("DELETE FROM mail WHERE id = ?", mail_id)
                self._forget_unsent_reminder(mail)
                return
        message = {"to": mail["to_addr"], "subject": mail["subject"],
                   "body": mail["body"], "kind": mail["kind"]}
        if mail["reply_to"]:
            message["reply_to"] = json.loads(mail["reply_to"])
        try:
            self.sender.send(message, f"{mail['created_at'].replace(':', '')}-{mail['id']:08d}-{mail['uid'][:8]}")
        except Exception as e:
            logging.error("Could not send %s mail (id %s): %s", mail["kind"], mail_id, e)
            self._failed(mail, f"{type(e).__name__}: {e}"[:500])
            return
        with self.db.transaction():
            self.db.run("DELETE FROM mail WHERE id = ?", mail_id)

    def _failed(self, mail, error):
        now = self.now()
        deadline = clock.parse(mail["created_at"]) + timedelta(hours=self.retry_hours)
        wait = RETRY_MINUTES[min(mail["attempts"], len(RETRY_MINUTES) - 1)]
        next_attempt = min(now + timedelta(minutes=wait), max(deadline, now + timedelta(minutes=1)))
        with self.db.transaction():
            self.db.run("UPDATE mail SET attempts = attempts + 1, last_error = ?, "
                        "next_attempt = ?, gave_up = ? WHERE id = ?",
                        error, clock.stamp(next_attempt), int(now >= deadline), mail["id"])

    def _forget_unsent_reminder(self, mail):
        """If they left before their reminder could go, they get one should they rejoin."""
        if mail["kind"] == "reminder":
            self.db.run(
                "DELETE FROM reminders WHERE trip_id = ? AND member_id = ? AND time_version = ? "
                "AND NOT EXISTS (SELECT 1 FROM bookings WHERE trip_id = ? AND member_id = ? "
                "AND state = 'going')", mail["trip_id"], mail["member_id"], mail["time_version"],
                mail["trip_id"], mail["member_id"])

    def _obsolete(self, mail):
        """Whether this mail should no longer go at all."""
        if mail["attempts"] and self.now() > clock.parse(mail["created_at"]) + timedelta(hours=self.retry_hours):
            return True
        if mail["kind"] not in ("reminder", "offer"):
            return False
        trip = self.db.one("SELECT * FROM trips WHERE id = ?", mail["trip_id"])
        if trip["cancelled"] or trip["starts_at"] <= clock.stamp(self.now()):
            return True
        booking = self.db.one("SELECT state FROM bookings WHERE trip_id = ? AND member_id = ?",
                              mail["trip_id"], mail["member_id"])
        wanted = "going" if mail["kind"] == "reminder" else "waiting"
        return (booking is None or booking["state"] != wanted
                or mail["time_version"] != trip["time_version"])

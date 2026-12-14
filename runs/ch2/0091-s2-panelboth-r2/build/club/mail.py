"""Writing, queueing and sending email.

Mail is queued in the same transaction as the change it reports and sent
afterwards, so a change is never lost because mail is down.
"""

import importlib
import json
import logging
import os
import threading
import uuid

from . import clock

LOGIN_PAGE = "https://club.example/login"


class OutboxSender:
    """Writes each message as a JSON file in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.outbox = os.path.join(data_dir, "outbox")
        self.scratch = os.path.join(data_dir, "tmp")
        os.makedirs(self.outbox, exist_ok=True)
        os.makedirs(self.scratch, exist_ok=True)

    def send(self, message, name):
        # Written elsewhere and moved, so a half-written file is never seen.
        # The same mail always has the same name, so a resend after a crash
        # replaces the file rather than adding a second one.
        temporary = os.path.join(self.scratch, name)
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(message, handle, ensure_ascii=False, indent=1)
        os.replace(temporary, os.path.join(self.outbox, name))


class ModuleSender:
    """Hands each message to `send(message)` in the module named by MAIL_SENDER.

    `message` is a dict with to, subject, body, kind and reply_to. Raising an
    exception means it was not sent. The module should use its own timeout.
    """

    def __init__(self, module_name):
        self.module = importlib.import_module(module_name)
        if not callable(getattr(self.module, "send", None)):
            raise ImportError(f"{module_name} has no send(message) function")

    def send(self, message, name):
        self.module.send(message)


class Mailer:
    def __init__(self, database, config, the_clock, words, sender):
        self.database = database
        self.config = config
        self.clock = the_clock
        self.words = words
        self.sender = sender
        # Writing files is quick enough to do before replying to a request.
        # Anything else is left to the background thread.
        self.immediate = isinstance(sender, OutboxSender)
        self.wake = threading.Event()
        self._sending = threading.Lock()

    def queue(self, db, kind, recipient, values, *, reply_to=None,
              about_member_id=None, booking_id=None, expires_at=None):
        values = dict(values, login_page=LOGIN_PAGE)
        subject, body = self.words.render(kind, values)
        now = self.clock.now()
        db.execute(
            "INSERT INTO mail (uid, recipient, subject, body, kind, reply_to, about_member_id,"
            " booking_id, created_at, expires_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (uuid.uuid4().hex, recipient, subject, body, kind,
             json.dumps(reply_to or [a for a in [self.config.club_contact] if a]),
             about_member_id, booking_id, now, expires_at))

    def after_change(self):
        if self.immediate:
            self.flush()
        else:
            self.wake.set()

    def flush(self):
        """Try every message that is due, oldest first."""
        with self._sending:
            last_id = 0
            while True:
                row = self._next_due(last_id)
                if row is None:
                    return
                last_id = row["id"]
                self._attempt(row)

    def _next_due(self, after_id):
        now = self.clock.now()
        with self.database.transaction() as db:
            db.execute(
                "UPDATE mail SET gave_up = 1, error = COALESCE(error, 'Not sent in time')"
                " WHERE gave_up = 0 AND expires_at <= ?", (now,))
            return db.execute(
                "SELECT * FROM mail WHERE id > ? AND gave_up = 0 AND"
                " (next_attempt_at IS NULL OR next_attempt_at <= ?) ORDER BY id LIMIT 1",
                (after_id, now)).fetchone()

    def _attempt(self, row):
        message = {"to": row["recipient"], "subject": row["subject"], "body": row["body"],
                   "kind": row["kind"], "reply_to": json.loads(row["reply_to"])}
        name = f"{row['id']:08d}-{row['kind']}-{row['uid'][:8]}.json"
        failure = None
        try:
            self.sender.send(message, name)
        except Exception as error:  # whatever the mail module raises
            failure = f"{type(error).__name__}: {error}"[:500]
            logging.error("Mail %s (%s) was not sent: %s", row["id"], row["kind"],
                          type(error).__name__)
        now = self.clock.now()
        with self.database.transaction() as db:
            if failure is None:
                db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
                return
            give_up = now >= row["created_at"] + self.config.mail_retry_hours * 3600
            db.execute(
                "UPDATE mail SET attempts = attempts + 1, last_tried_at = ?, error = ?,"
                " next_attempt_at = ?, gave_up = ? WHERE id = ?",
                (now, failure, now + self.config.mail_retry_minutes * 60, give_up, row["id"]))


def drop_unsent(db, booking_id, *kinds):
    """Forget queued mail that is no longer true for a booking."""
    for kind in kinds:
        db.execute("DELETE FROM mail WHERE booking_id = ? AND kind = ?", (booking_id, kind))


def failures(db):
    rows = db.execute("SELECT * FROM mail WHERE error IS NOT NULL ORDER BY id")
    return [{"to": row["recipient"], "subject": row["subject"], "kind": row["kind"],
             "created_at": clock.iso(row["created_at"]),
             "last_tried_at": clock.iso(row["last_tried_at"]),
             "attempts": row["attempts"], "error": row["error"],
             "retrying": not row["gave_up"]} for row in rows]


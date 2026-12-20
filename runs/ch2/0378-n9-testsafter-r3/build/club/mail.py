"""The mail queue. Mail is queued in the same transaction as the change it reports,
then sent afterwards, so a broken mail service never loses a sign-up."""
import importlib
import json
import logging
import threading
from datetime import timedelta

from . import outbox, templates
from .clock import parse, stamp

log = logging.getLogger("club")


def load_sender(name):
    """The module named by MAIL_SENDER, or the outbox."""
    if not name:
        return outbox
    module = importlib.import_module(name)
    if not callable(getattr(module, "send", None)):
        raise ImportError(f"MAIL_SENDER module {name!r} has no send(message) function")
    return module


class Mailer:
    def __init__(self, db, clock, config, sender):
        self.db, self.clock, self.config, self.sender = db, clock, config, sender
        self._sending = threading.Lock()
        self.wake = threading.Event()

    def queue(self, kind, to, values, reply_to=None):
        subject, body = templates.render(kind, values)
        self.db.run(
            "INSERT INTO mail (recipient, subject, body, kind, reply_to) VALUES (?, ?, ?, ?, ?)",
            to, " ".join(subject.split()), body, kind,
            json.dumps(reply_to) if reply_to else None)

    def kick(self):
        """Call after committing. The outbox is written at once; a real mail service is left
        to the background thread, so that no request ever waits for it."""
        if self.sender is outbox:
            self.deliver_due()
        else:
            self.wake.set()

    def deliver_due(self):
        with self._sending:
            due = self.db.all(
                "SELECT * FROM mail WHERE sent_at IS NULL AND gave_up = 0 "
                "AND (next_try_at IS NULL OR next_try_at <= ?) ORDER BY id",
                stamp(self.clock.now()))
            for row in due:
                self._deliver(row)

    def _deliver(self, row):
        message = {"to": row["recipient"], "subject": row["subject"],
                   "body": row["body"], "kind": row["kind"]}
        if row["reply_to"]:
            message["reply_to"] = json.loads(row["reply_to"])
        try:
            self.sender.send(message)
        except Exception as error:
            self._failed(row, error)
            return
        # The body is dropped once sent: login mail carries a working token.
        self.db.run("UPDATE mail SET sent_at = ?, body = '' WHERE id = ?",
                    stamp(self.clock.now()), row["id"])

    def _failed(self, row, error):
        now = self.clock.now()
        first = parse(row["first_failed_at"]) if row["first_failed_at"] else now
        retry = now + timedelta(minutes=self.config["mail_retry_minutes"])
        gave_up = retry > first + timedelta(hours=self.config["mail_retry_hours"])
        log.error("Could not send %s mail %s: %s", row["kind"], row["id"], error)
        self.db.run(
            "UPDATE mail SET first_failed_at = ?, last_tried_at = ?, next_try_at = ?, "
            "attempts = attempts + 1, error = ?, gave_up = ? WHERE id = ?",
            stamp(first), stamp(now), stamp(retry), str(error)[:500], int(gave_up), row["id"])

    def failures(self):
        rows = self.db.all(
            "SELECT * FROM mail WHERE sent_at IS NULL AND first_failed_at IS NOT NULL ORDER BY id")
        return [{"id": r["id"], "to": r["recipient"], "subject": r["subject"], "kind": r["kind"],
                 "first_failed_at": r["first_failed_at"], "last_tried_at": r["last_tried_at"],
                 "attempts": r["attempts"], "error": r["error"],
                 "retrying": not r["gave_up"]} for r in rows]

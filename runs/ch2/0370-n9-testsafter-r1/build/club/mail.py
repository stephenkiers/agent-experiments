"""Queueing email, and handing it to whatever sends it.

A message is queued in the same transaction as the change that caused it, so it
is neither lost nor sent for something that didn't happen. A separate thread
then sends it, so a broken mail service never stops a sign-up.
"""
import importlib
import json
import os
import threading
import uuid
from datetime import timedelta

from . import errors, times

RETRY_FOR = timedelta(hours=24)
RETRY_MINUTES = (1, 5, 15, 30, 60)  # then every 60


def queue(ctx, kind, to, values, *, trip=None, member_id=None, about_id=None):
    """Queue one email. `trip` is the trips row for mail about a trip."""
    subject, body = ctx.templates.render(kind, values)
    reply_to = []
    if trip is not None:
        reply_to = [row["email"] for row in contacts(ctx, trip["id"])]
    if not reply_to and ctx.settings["club_contact"]:
        reply_to = [ctx.settings["club_contact"]]
    ctx.run(
        """INSERT INTO mail (uid, to_addr, subject, body, kind, reply_to,
                             trip_id, member_id, about_id, expires_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        uuid.uuid4().hex, to, subject, body, kind, json.dumps(reply_to),
        None if trip is None else trip["id"], member_id, about_id,
        None if trip is None else trip["starts_at"])


def contacts(ctx, trip_id):
    """The organisers to whom replies about this trip go."""
    return ctx.all(
        """SELECT m.id, m.name, m.email FROM trip_contacts c
           JOIN members m ON m.id = c.member_id
           WHERE c.trip_id = ? AND m.active = 1 AND m.organiser = 1 ORDER BY m.id""",
        trip_id)


def failures(ctx):
    return [{
        "id": row["id"],
        "to": row["to_addr"],
        "subject": row["subject"],
        "kind": row["kind"],
        "first_failed_at": row["first_failed_at"],
        "attempts": row["attempts"],
        "last_error": row["last_error"],
        "retrying": bool(row["retrying"]),
    } for row in ctx.all("SELECT * FROM mail WHERE attempts > 0 ORDER BY id")]


class Outbox:
    """The default sender: one JSON file per email in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.folder = os.path.join(data_dir, "outbox")
        os.makedirs(self.folder, exist_ok=True)

    def send(self, message):
        # The name comes from the message, so sending it again after a crash
        # replaces the file rather than making a second email.
        name = f"{message['id']}.json"
        partial = os.path.join(self.folder, f".{name}.partial")
        with open(partial, "w", encoding="utf-8") as handle:
            json.dump({key: value for key, value in message.items() if key != "id"}, handle)
        os.replace(partial, os.path.join(self.folder, name))


def load_sender(module_name, data_dir):
    """MAIL_SENDER names a module with send(message); unset means the outbox."""
    if not module_name:
        return Outbox(data_dir)
    module = importlib.import_module(module_name)
    if not callable(getattr(module, "send", None)):
        raise ImportError(f"MAIL_SENDER module {module_name} has no send(message) function")
    return module


class Postman(threading.Thread):
    """Sends queued mail, retrying failures for 24 hours."""

    def __init__(self, database, data_dir, sender):
        super().__init__(daemon=True)
        self.database = database
        self.data_dir = data_dir
        self.sender = sender
        self._wake = threading.Event()
        self._passed = threading.Condition()
        self._passes_begun = 0
        self._passes_done = 0
        self._stopping = False

    def stop(self):
        self._stopping = True
        self._wake.set()

    def run(self):
        while not self._stopping:
            self._wake.wait(0.5)
            self._wake.clear()
            with self._passed:
                self._passes_begun += 1
            try:
                self.deliver_due()
            except Exception as problem:
                errors.record(self.data_dir, f"Sending mail failed: {type(problem).__name__}")
            with self._passed:
                self._passes_done = self._passes_begun
                self._passed.notify_all()

    def nudge(self):
        """Send what is queued now. With the outbox, wait (briefly) until it's written."""
        with self._passed:
            target = self._passes_begun + 1
            self._wake.set()
            if isinstance(self.sender, Outbox):
                self._passed.wait_for(lambda: self._passes_done >= target, timeout=2)

    def deliver_due(self):
        stamp = times.store(times.now(self.data_dir))
        with self.database.transaction() as db:
            # Out of date: forget it, unless it failed and belongs on the failures list.
            db.execute("DELETE FROM mail WHERE expires_at <= ? AND attempts = 0", (stamp,))
            db.execute("UPDATE mail SET retrying = 0 WHERE expires_at <= ?", (stamp,))
            due = [row["id"] for row in db.execute(
                """SELECT id FROM mail WHERE retrying = 1
                   AND (next_attempt_at IS NULL OR next_attempt_at <= ?) ORDER BY id""",
                (stamp,))]
        for mail_id in due:
            self._deliver(mail_id)

    def _deliver(self, mail_id):
        with self.database.transaction() as db:
            row = db.execute("SELECT * FROM mail WHERE id = ?", (mail_id,)).fetchone()
        if row is None:  # withdrawn in the meantime
            return
        message = {
            "id": f"{row['id']:08d}-{row['uid']}",
            "to": row["to_addr"],
            "subject": row["subject"],
            "body": row["body"],
            "kind": row["kind"],
            "reply_to": json.loads(row["reply_to"]),
        }
        try:
            self.sender.send(message)
        except Exception as problem:
            self._failed(row, problem)
            return
        with self.database.transaction() as db:
            db.execute("DELETE FROM mail WHERE id = ?", (mail_id,))

    def _failed(self, row, problem):
        now = times.now(self.data_dir)
        first = times.parse(row["first_failed_at"]) if row["first_failed_at"] else now
        give_up_at = first + RETRY_FOR
        attempts = row["attempts"] + 1
        wait = RETRY_MINUTES[min(attempts, len(RETRY_MINUTES)) - 1]
        with self.database.transaction() as db:
            db.execute(
                """UPDATE mail SET attempts = ?, first_failed_at = ?, next_attempt_at = ?,
                                   last_error = ?, retrying = ? WHERE id = ?""",
                (attempts, times.store(first),
                 times.store(min(now + timedelta(minutes=wait), give_up_at)),
                 f"{type(problem).__name__}: {problem}"[:500], int(now < give_up_at), row["id"]))
        errors.record(self.data_dir,
                      f"Mail {row['id']} ({row['kind']}) not sent: {type(problem).__name__}")

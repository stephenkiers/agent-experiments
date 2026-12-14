"""Email: wording, the queue, and delivery.

Mail is queued in the database in the same transaction as the change it reports, then
delivered by a background thread. So a mail service being down never loses a sign-up,
and nothing is sent for a change that didn't happen.

To use a real mail service, write a class with a `send(message)` method that raises on
failure, and set MAIL_SENDER=your_module:YourClass.
"""
import importlib
import json
import os
import secrets
import string
import sys
import threading
import traceback
from pathlib import Path

from .clock import DAY, HOUR
from .wording import BUILT_IN, REQUIRED

RETRY_EVERY = HOUR
GIVE_UP_AFTER = 3 * DAY
TEMPLATES = Path(__file__).resolve().parent.parent / "templates"


class OutboxSender:
    """Saves each email as a JSON file in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.folder = data_dir / "outbox"

    def send(self, message):
        self.folder.mkdir(parents=True, exist_ok=True)
        content = {key: message[key] for key in ("to", "subject", "body", "kind", "reply_to")}
        target = self.folder / f"{message['id']:08d}-{message['ref']}.json"
        partial = target.with_suffix(".part")
        partial.write_text(json.dumps(content, indent=2))
        os.replace(partial, target)  # readers never see half a file


def load_sender(setting, data_dir):
    if setting in ("", "outbox"):
        return OutboxSender(data_dir)
    module, _, name = setting.partition(":")
    return getattr(importlib.import_module(module), name)()


def render(kind, values):
    """The secretary's wording from templates/<kind>.txt, or ours if that is missing or broken."""
    try:
        text = (TEMPLATES / f"{kind}.txt").read_text(encoding="utf-8-sig")
        return _fill(kind, text, values)
    except (OSError, ValueError, KeyError) as error:
        print(f"template {kind}.txt not usable ({error!r}); using built-in wording", file=sys.stderr)
        return _fill(kind, BUILT_IN[kind], values)


def _fill(kind, text, values):
    first, _, body = text.partition("\n")
    if not first.startswith("Subject:") or not body.strip():
        raise ValueError("needs a 'Subject:' first line and a body")
    for name in REQUIRED.get(kind, ()):
        if f"${name}" not in body and f"${{{name}}}" not in body:
            raise ValueError(f"must include ${name}")
    subject = string.Template(first[len("Subject:"):].strip()).substitute(values)
    body = string.Template(body.strip("\n")).substitute(values)
    return subject, body.rstrip() + "\n"


class Mailer:
    def __init__(self, database, clock, sender):
        self.database = database
        self.clock = clock
        self.sender = sender
        self._changed = threading.Condition()
        self._asked = 0
        self._done = 0

    def queue(self, tx, kind, recipient, reply_to, values):
        subject, body = render(kind, values)
        tx.run("INSERT INTO mail (ref, recipient, reply_to, kind, subject, body, created_at, next_attempt)"
               " VALUES (?,?,?,?,?,?,?,?)",
               secrets.token_hex(4), recipient, json.dumps(reply_to), kind, subject, body, tx.now, tx.now)

    def flush(self, timeout):
        """Wake the delivery thread and wait (briefly) for it to try what is queued."""
        with self._changed:
            self._asked += 1
            target = self._asked
            self._changed.notify_all()
            self._changed.wait_for(lambda: self._done >= target, timeout)

    def run_forever(self):
        while True:
            with self._changed:
                self._changed.wait_for(lambda: self._asked > self._done, 0.5)
                asked = self._asked
            try:
                self.deliver_due()
            except Exception:
                traceback.print_exc()
            with self._changed:
                self._done = asked
                self._changed.notify_all()

    def deliver_due(self):
        now = self.clock.now()
        with self.database.lock:
            due = self.database.connection.execute(
                "SELECT * FROM mail WHERE sent_at IS NULL AND gave_up = 0 AND next_attempt <= ? ORDER BY id",
                (now,)).fetchall()
        for row in due:
            message = dict(row, to=row["recipient"], reply_to=json.loads(row["reply_to"]))
            try:
                self.sender.send(message)  # outside the lock: it may be slow
            except Exception as error:
                print(f"mail {row['id']} ({row['kind']}) failed: {error}", file=sys.stderr)
                with self.database.transaction() as db:
                    db.execute("UPDATE mail SET attempts = attempts + 1, error = ?, next_attempt = ?,"
                               " gave_up = ? WHERE id = ?",
                               (str(error)[:500], now + RETRY_EVERY,
                                int(now - row["created_at"] >= GIVE_UP_AFTER), row["id"]))
            else:
                with self.database.transaction() as db:
                    # The body can hold a login link, so don't keep it once it has gone.
                    db.execute("UPDATE mail SET sent_at = ?, body = '' WHERE id = ?", (now, row["id"]))

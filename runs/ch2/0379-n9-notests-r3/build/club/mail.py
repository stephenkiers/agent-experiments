"""Writing emails from the templates, queueing them and sending them.

An email is queued in the same transaction as the change it reports, so neither
can be lost without the other. It is removed from the queue once sent.
"""

import importlib
import json
import logging
import os
import re
import threading

from .settings import StartupError

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES = os.path.join(ROOT, "templates")           # the secretary edits these
ORIGINALS = os.path.join(ROOT, "club", "originals")   # used if an edit breaks one

TRIP = {"name", "trip_title", "trip_time"}
PLACEHOLDERS = {
    "login": {"name", "link"},
    "welcome": {"name"},
    "signed_up": TRIP | {"guest_name"},
    "waiting": TRIP | {"guest_name", "position"},
    "dropped_out": TRIP,
    "promoted": TRIP | {"guest_name"},
    "offer": TRIP,
    "guest_changed": TRIP | {"guest_name"},
    "time_changed": TRIP | {"old_time"},
    "cancelled": TRIP,
    "reopened": TRIP,
    "reminder": TRIP | {"guest_name"},
    "late_dropout": TRIP | {"dropped_name", "waiting_list"},
}
REQUIRED = {"login": {"link"}}
PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")


def read_template(path, kind):
    """(subject, body) from a template file; ValueError says what is wrong with it."""
    with open(path, encoding="utf-8-sig") as file:
        lines = file.read().split("\n")
    if len(lines) < 3 or not lines[0].startswith("Subject:") or lines[1].strip():
        raise ValueError("it must start with a 'Subject:' line and then a blank line")
    subject = lines[0][len("Subject:"):].strip()
    body = "\n".join(lines[2:])
    if not subject or not body.strip():
        raise ValueError("the subject or the body is empty")
    text = subject + "\n" + body
    used = set(PLACEHOLDER.findall(text))
    if used - PLACEHOLDERS[kind]:
        raise ValueError(f"unknown placeholders: {', '.join(sorted(used - PLACEHOLDERS[kind]))}")
    if REQUIRED.get(kind, set()) - used:
        raise ValueError(f"missing placeholders: {', '.join(sorted(REQUIRED[kind] - used))}")
    if re.search(r"[{}]", PLACEHOLDER.sub("", text)):
        raise ValueError("there is a stray { or }")
    return subject, body


def render(kind, values):
    try:
        subject, body = read_template(os.path.join(TEMPLATES, f"{kind}.txt"), kind)
    except (OSError, ValueError) as problem:
        logging.warning("templates/%s.txt is broken, sending the original: %s", kind, problem)
        subject, body = read_template(os.path.join(ORIGINALS, f"{kind}.txt"), kind)

    def fill(text):
        return PLACEHOLDER.sub(lambda match: str(values[match[1]]), text)

    return " ".join(fill(subject).split()), fill(body)


class Mailer:
    def __init__(self, data_dir, db, clock, settings, sender_name):
        self._db = db
        self._clock = clock
        self._settings = settings
        self._outbox = os.path.join(data_dir, "outbox")
        self._partial = os.path.join(data_dir, "outbox.partial")
        self._delivering = threading.Lock()
        self.wake = threading.Event()
        self._custom = bool(sender_name)
        if self._custom:
            try:
                self._send = importlib.import_module(sender_name).send
            except Exception as problem:
                raise StartupError(f"MAIL_SENDER={sender_name} cannot be used: {problem!r}")
        else:
            os.makedirs(self._outbox, exist_ok=True)
            self._send = None

    def queue(self, kind, recipient, values, reply_to, trip_id=None):
        subject, body = render(kind, values)
        self._db.run(
            "INSERT INTO mail (recipient, subject, body, kind, reply_to, trip_id)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            recipient, subject, body, kind, json.dumps(reply_to), trip_id)

    def abandon(self, where, *values):
        """Stop trying to send queued mail that is out of date; it stays listed if it had failed."""
        self._db.run(f"DELETE FROM mail WHERE attempts = 0 AND {where}", *values)
        self._db.run(f"UPDATE mail SET retrying = 0 WHERE {where}", *values)

    def after_request(self):
        """Send new mail now. A mail service of the club's own is left to the mail thread,
        so that it cannot slow replies down (or reveal by the delay who is a member)."""
        if self._custom:
            self.wake.set()
        else:
            self.deliver_due()

    def deliver_due(self):
        with self._delivering:
            due = self._db.all(
                "SELECT id FROM mail WHERE retrying = 1 AND next_try_at <= ? ORDER BY id",
                self._clock.now())
            for row in due:
                self._deliver(row["id"])

    def _deliver(self, mail_id):
        row = self._db.one("SELECT * FROM mail WHERE id = ? AND retrying = 1", mail_id)
        if row is None:
            return
        message = {"to": row["recipient"], "subject": row["subject"], "body": row["body"],
                   "kind": row["kind"], "reply_to": json.loads(row["reply_to"])}
        try:
            if self._custom:
                self._send(message)
            else:
                self._write_to_outbox(mail_id, message)
        except Exception as problem:
            logging.warning("Could not send %s mail %s: %r", row["kind"], mail_id, problem)
            self._record_failure(row, problem)
        else:
            with self._db.transaction():
                self._db.run("DELETE FROM mail WHERE id = ?", mail_id)

    def _record_failure(self, row, problem):
        now = self._clock.now()
        first = now if row["first_failed_at"] is None else row["first_failed_at"]
        with self._db.transaction():
            self._db.run(
                "UPDATE mail SET attempts = attempts + 1, first_failed_at = ?, last_tried_at = ?,"
                " next_try_at = ?, error = ?, retrying = retrying AND ? WHERE id = ?",
                first, now, now + self._settings.mail_retry_minutes * 60, repr(problem),
                now < first + self._settings.mail_retry_hours * 3600, row["id"])

    def _write_to_outbox(self, mail_id, message):
        # Named after the queue entry, so a repeat after a crash overwrites rather than adds.
        with open(self._partial, "w", encoding="utf-8") as file:
            json.dump(message, file, indent=2)
        os.replace(self._partial, os.path.join(self._outbox, f"{mail_id:08d}.json"))

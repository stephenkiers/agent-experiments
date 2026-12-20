"""Writing emails from the templates, queueing them and delivering them."""

import importlib
import json
import logging
import os
import secrets
import string
import threading
from datetime import timedelta

from . import clock
from .config import ConfigError
from .db import all_rows, one
from .wording import STANDARD

LOGIN_URL = "https://club.example/login"
PLACEHOLDERS = (
    "name", "trip_title", "starts_at", "old_starts_at", "meeting_point",
    "link", "position", "reason", "member_name", "news",
)
log = logging.getLogger("club")


class OutboxSender:
    """The default sender: one JSON file per email in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.outbox = data_dir / "outbox"
        self.scratch = data_dir / "tmp"
        self.outbox.mkdir(exist_ok=True)
        self.scratch.mkdir(exist_ok=True)

    def send(self, message, ref):
        partial = self.scratch / f"{ref}.json"
        partial.write_text(json.dumps(message, indent=2), encoding="utf-8")
        os.replace(partial, self.outbox / f"{ref}.json")


class ModuleSender:
    """A module named by MAIL_SENDER that provides send(message)."""

    def __init__(self, name):
        try:
            module = importlib.import_module(name)
        except Exception as error:
            raise ConfigError(f"MAIL_SENDER module {name!r} could not be imported: {error}") from error
        if not callable(getattr(module, "send", None)):
            raise ConfigError(f"MAIL_SENDER module {name!r} has no send(message) function")
        self.module = module

    def send(self, message, ref):
        self.module.send(message)


class Mailer:
    def __init__(self, db, clock_, settings, templates_dir, sender):
        self.db = db
        self.clock = clock_
        self.settings = settings
        self.templates_dir = templates_dir
        self.sender = sender
        self.immediate = isinstance(sender, OutboxSender)
        self.wake = threading.Event()
        self._sending = threading.Lock()

    def render(self, kind, values):
        values = {key: values.get(key, "") for key in PLACEHOLDERS}
        try:
            text = (self.templates_dir / f"{kind}.txt").read_text(encoding="utf-8-sig")
            if kind == "login" and "$link" not in text and "${link}" not in text:
                raise ValueError("the login email has no $link")
            return self._fill(text, values)
        except (OSError, ValueError, KeyError) as error:
            log.error("Template %s.txt is broken (%r); standard wording used", kind, error)
            return self._fill(STANDARD[kind], values)

    @staticmethod
    def _fill(text, values):
        first, _, rest = text.partition("\n")
        blank, _, body = rest.partition("\n")
        if not first.startswith("Subject:") or blank.strip() or not body.strip():
            raise ValueError("expected 'Subject: ...', a blank line, then the message")
        subject = string.Template(first[len("Subject:"):].strip()).substitute(values)
        return " ".join(subject.split()), string.Template(body).substitute(values)

    def queue(self, conn, kind, to, member_id, values, reply_to, trip=None, about_id=None):
        subject, body = self.render(kind, values)
        conn.execute(
            "INSERT INTO mail (ref, member_id, about_id, trip_id, trip_starts_at, recipient,"
            " subject, body, kind, reply_to, next_attempt) VALUES (?,?,?,?,?,?,?,?,?,?,'')",
            (
                f"{secrets.token_hex(8)}-{kind}", member_id, about_id,
                trip["id"] if trip else None, trip["starts_at"] if trip else None,
                to, subject, body, kind, json.dumps(reply_to),
            ),
        )

    @staticmethod
    def withdraw(conn, kind, trip_id):
        """Stop unsent mail of one kind about a trip; failed mail stays on the
        failures list. Returns the ids of the members it was for."""
        where = " WHERE kind = ? AND trip_id = ? AND next_attempt IS NOT NULL"
        members = [row["member_id"] for row in all_rows(
            conn, "SELECT member_id FROM mail" + where, kind, trip_id)]
        conn.execute("DELETE FROM mail" + where + " AND attempts = 0", (kind, trip_id))
        conn.execute("UPDATE mail SET next_attempt = NULL" + where, (kind, trip_id))
        return members

    def dispatch(self):
        """Called after each change. Outbox files are written before the caller
        gets a reply; a real mail service is left to the background thread so
        that a slow one holds nobody up."""
        if self.immediate:
            self.deliver_due()
        else:
            self.wake.set()

    def deliver_due(self):
        with self._sending:
            with self.db.transaction() as conn:
                now = clock.stamp(self.clock.now())
                due = [row["id"] for row in all_rows(
                    conn, "SELECT id FROM mail WHERE next_attempt <= ? ORDER BY id", now)]
            for mail_id in due:
                self._deliver(mail_id)

    def _deliver(self, mail_id):
        now = self.clock.now()
        with self.db.transaction() as conn:
            row = one(conn, "SELECT * FROM mail WHERE id = ?", mail_id)
            if row is None:
                return
            if self._out_of_date(conn, row, clock.stamp(now)):
                if row["attempts"]:
                    conn.execute("UPDATE mail SET next_attempt = NULL WHERE id = ?", (mail_id,))
                else:
                    conn.execute("DELETE FROM mail WHERE id = ?", (mail_id,))
                return
        message = {
            "to": row["recipient"], "subject": row["subject"], "body": row["body"],
            "kind": row["kind"], "reply_to": json.loads(row["reply_to"]),
        }
        try:
            self.sender.send(message, row["ref"])
        except Exception as error:
            log.error("Could not send %s email %s: %r", row["kind"], mail_id, error)
            self._failed(row, now, error)
        else:
            with self.db.transaction() as conn:
                conn.execute("DELETE FROM mail WHERE id = ?", (mail_id,))

    def _failed(self, row, now, error):
        """Retry after 1, 2, 4 ... minutes (at most hourly) until the limit."""
        attempts = row["attempts"] + 1
        first = clock.parse(row["first_failed_at"]) if row["first_failed_at"] else now
        deadline = first + timedelta(hours=self.settings["mail_retry_hours"])
        retry = None
        if now < deadline:
            wait = timedelta(minutes=min(2 ** min(attempts - 1, 6), 60))
            retry = clock.stamp(min(now + wait, deadline))
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE mail SET attempts = ?, first_failed_at = ?, last_error = ?,"
                " next_attempt = ? WHERE id = ?",
                (attempts, clock.stamp(first), str(error)[:500], retry, row["id"]),
            )

    @staticmethod
    def _out_of_date(conn, row, now):
        """A reminder, offer or trip status that no longer applies must not be sent."""
        if row["kind"] not in ("reminder", "place_offered", "cancelled", "reopened"):
            return False
        trip = one(conn, "SELECT * FROM trips WHERE id = ?", row["trip_id"])
        signup = one(conn, "SELECT * FROM signups WHERE trip_id = ? AND member_id = ?",
                     row["trip_id"], row["member_id"])
        if row["kind"] == "cancelled":
            return not trip["cancelled"]
        if trip["cancelled"] or trip["starts_at"] <= now or signup is None:
            return True
        if row["kind"] == "reminder":
            return signup["status"] != "going" or trip["starts_at"] != row["trip_starts_at"]
        if row["kind"] == "reopened":
            return False
        return signup["status"] != "waiting" or not signup["offered"]

    def failures(self, conn):
        rows = all_rows(conn, "SELECT * FROM mail WHERE attempts > 0 ORDER BY id")
        return [
            {
                "to": row["recipient"], "subject": row["subject"], "kind": row["kind"],
                "attempts": row["attempts"], "first_failed_at": row["first_failed_at"],
                "last_error": row["last_error"], "retrying": row["next_attempt"] is not None,
            }
            for row in rows
        ]

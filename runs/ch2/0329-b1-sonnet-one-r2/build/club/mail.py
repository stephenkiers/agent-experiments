"""Outgoing mail: queued in the database with the change that caused it, then
delivered. A failed delivery is retried and never undoes the change.

A sender is anything with send(message). MAIL_SENDER names a module to use;
without it, mail is written to DATA_DIR/outbox/.
"""
import importlib
import json
import logging
import os
import secrets
import threading
from datetime import timedelta

from . import clock
from .settings import BadSetting


class Outbox:
    """Writes each message as a JSON file. Sending the same message again
    overwrites the same file, so a crash can't produce two copies."""

    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.folder = os.path.join(data_dir, "outbox")
        os.makedirs(self.folder, exist_ok=True)

    def write(self, name, message):
        temporary = os.path.join(self.data_dir, f".{name}.tmp")
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(message, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, os.path.join(self.folder, f"{name}.json"))


def load_sender(module_name):
    try:
        module = importlib.import_module(module_name)
    except Exception as error:
        raise BadSetting(f"MAIL_SENDER: cannot import {module_name!r}: {error}") from None
    if not callable(getattr(module, "send", None)):
        raise BadSetting(f"MAIL_SENDER: {module_name!r} has no send(message) function")
    return module


class Mailer:
    def __init__(self, settings, db, clock_):
        self.settings = settings
        self.db = db
        self.clock = clock_
        self.custom = load_sender(settings.mail_sender) if settings.mail_sender else None
        self.outbox = None if self.custom else Outbox(settings.data_dir)
        self._delivering = threading.Lock()
        self.wake = threading.Event()

    def queue(self, kind, to, subject, body, *, reply_to=None, trip_id=None,
              member_id=None, expires_at=None):
        """Add a message. Call inside a transaction."""
        now = clock.text(self.clock.now())
        self.db.run(
            "INSERT INTO mail (uid, to_address, subject, body, kind, reply_to, trip_id,"
            " member_id, created_at, expires_at, next_attempt)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            secrets.token_hex(8), to, subject, body, kind,
            json.dumps(reply_to) if reply_to else None,
            trip_id, member_id, now, expires_at, now)

    def withdraw(self, kinds, trip_id, member_id=None):
        """Stop messages that are no longer true. Ones that already failed stay listed."""
        marks = ",".join("?" * len(kinds))
        where = f"kind IN ({marks}) AND trip_id = ?"
        values = [*kinds, trip_id]
        if member_id is not None:
            where += " AND member_id = ?"
            values.append(member_id)
        self.db.run(f"DELETE FROM mail WHERE {where} AND attempts = 0", *values)
        self.db.run(f"UPDATE mail SET gave_up = 1 WHERE {where}", *values)

    def after_change(self):
        """Call after committing. The outbox is quick, so write it before replying;
        a real mail service is left to the background thread."""
        if self.custom:
            self.wake.set()
            return
        try:
            self.deliver_due()
        except Exception:       # the change is saved; the background thread will retry
            logging.exception("Mail delivery failed")

    def deliver_due(self):
        with self._delivering:
            with self.db.transaction():
                due = [row["id"] for row in self.db.all(
                    "SELECT id FROM mail WHERE gave_up = 0 AND next_attempt <= ? ORDER BY id",
                    clock.text(self.clock.now()))]
            for mail_id in due:
                self._deliver(mail_id)

    def _deliver(self, mail_id):
        with self.db.transaction():
            row = self.db.one("SELECT * FROM mail WHERE id = ? AND gave_up = 0", mail_id)
            if row is None:
                return
            now = self.clock.now()
            deadline = clock.parse(row["created_at"]) + timedelta(
                hours=self.settings.mail_retry_hours)
            if row["expires_at"] and clock.text(now) >= row["expires_at"]:
                if row["attempts"]:
                    self.db.run("UPDATE mail SET gave_up = 1 WHERE id = ?", mail_id)
                else:
                    self.db.run("DELETE FROM mail WHERE id = ?", mail_id)
                return
            if row["attempts"] and now >= deadline:
                self.db.run("UPDATE mail SET gave_up = 1 WHERE id = ?", mail_id)
                return

        message = {"to": row["to_address"], "subject": row["subject"],
                   "body": row["body"], "kind": row["kind"]}
        if row["reply_to"]:
            message["reply_to"] = json.loads(row["reply_to"])
        try:
            if self.custom:
                self.custom.send(message)
            else:
                self.outbox.write(f"{row['id']:010d}-{row['uid']}", message)
        except Exception as error:
            # An error message might quote the body, and a login link is secret.
            detail = type(error).__name__
            if row["kind"] != "login":
                detail = f"{detail}: {error}"[:500]
            logging.warning("Mail %s (%s) failed: %s", mail_id, row["kind"], detail)
            attempts = row["attempts"] + 1
            delay = timedelta(minutes=min(2 ** min(attempts - 1, 6), 60))
            with self.db.transaction():
                self.db.run(
                    "UPDATE mail SET attempts = ?, last_error = ?, next_attempt = ?,"
                    " gave_up = ? WHERE id = ?",
                    attempts, detail, clock.text(max(min(now + delay, deadline), now)),
                    int(now >= deadline), mail_id)
        else:
            with self.db.transaction():
                self.db.run("DELETE FROM mail WHERE id = ?", mail_id)

    def failures(self):
        rows = self.db.all("SELECT * FROM mail WHERE attempts > 0 ORDER BY id")
        return [{"to": r["to_address"], "subject": r["subject"], "kind": r["kind"],
                 "created_at": r["created_at"], "attempts": r["attempts"],
                 "last_error": r["last_error"], "gave_up": bool(r["gave_up"])} for r in rows]

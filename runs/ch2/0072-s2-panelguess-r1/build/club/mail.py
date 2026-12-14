"""Outgoing mail. Messages are stored with the change that caused them, then sent by a
background thread, so a mail fault never loses a sign-up.

To use a real mail service, write a class with send(uid, message) that raises on failure, and set
MAIL_SENDER to "module:ClassName" (it is given the data folder when constructed).
"""
import importlib
import json
import logging
import os
import secrets
import threading
from pathlib import Path

from . import wording

HOUR = 3600
TIED_TO_TRIP = ("reminder", "offer")  # pointless once the trip has started


class FileSender:
    """No mail server yet: each message becomes a JSON file in DATA_DIR/outbox."""

    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.outbox = self.data_dir / "outbox"
        self.outbox.mkdir(exist_ok=True)

    def send(self, uid, message):
        self.outbox.mkdir(exist_ok=True)
        partial = self.data_dir / f".{uid}.tmp"
        partial.write_text(json.dumps(message, indent=2), encoding="utf-8")
        os.replace(partial, self.outbox / f"{uid}.json")  # readers never see half a file


def make_sender(name, data_dir):
    if name == "file":
        return FileSender(data_dir)
    module, _, cls = name.partition(":")
    try:
        return getattr(importlib.import_module(module), cls)(data_dir)
    except Exception as error:
        raise SystemExit(f"MAIL_SENDER {name!r} could not be loaded: {error}")


class Mailer:
    def __init__(self, app, sender):
        self.app, self.sender = app, sender
        self.cond = threading.Condition()
        self.asked = self.done = 0

    def send(self, kind, member, values, trip=None, to=None, reply_to=None):
        """Queue one message. Call inside a transaction."""
        config = self.app.config
        values = {"name": member["name"] if member else "", "club_name": config["club_name"],
                  "site_url": config["site_url"], **values}
        subject, body = wording.render(kind, values)
        if reply_to is None:
            reply_to = [config["club_contact"]] if config["club_contact"] else []
        now = self.app.clock.now()
        self.app.db.run(
            "INSERT INTO mail (uid, recipient, subject, body, kind, reply_to, trip_id, member_id,"
            " queued_at, next_try) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            secrets.token_hex(8), to or member["email"], subject, body, kind, json.dumps(reply_to),
            trip["id"] if trip else None, member["id"] if member else None, now, now)

    def record_failure(self, kind, member, subject, reason, trip_id):
        now = self.app.clock.now()
        self.app.db.run(
            "INSERT INTO mail (uid, recipient, subject, body, kind, reply_to, trip_id, member_id,"
            " queued_at, next_try, last_error, gave_up)"
            " VALUES (?, ?, ?, '', ?, '[]', ?, ?, ?, ?, ?, 1)",
            secrets.token_hex(8), member["email"], subject, kind, trip_id, member["id"],
            now, now, reason)

    def discard_unsent(self, trip_id, member_id=None, kinds=TIED_TO_TRIP):
        """Drop queued messages that are no longer true. Returns the kinds dropped."""
        dropped = []
        for row in self.app.db.all(
                "SELECT id, kind, member_id FROM mail WHERE trip_id = ? AND gave_up = 0", trip_id):
            if row["kind"] in kinds and member_id in (None, row["member_id"]):
                self.app.db.run("DELETE FROM mail WHERE id = ?", row["id"])
                dropped.append(row["kind"])
        return dropped

    def failures(self):
        rows = self.app.db.all("SELECT * FROM mail WHERE last_error != '' ORDER BY id")
        return [{"id": r["id"], "to": r["recipient"], "subject": r["subject"], "kind": r["kind"],
                 "queued_at": self.app.iso(r["queued_at"]),
                 "queued_at_local": self.app.times.short(r["queued_at"]),
                 "attempts": r["attempts"], "error": r["last_error"],
                 "retrying": not r["gave_up"]} for r in rows]

    # -- delivery ---------------------------------------------------------------------------

    def flush(self, timeout):
        """Wake the sending thread and give it a moment, so quick senders finish before we reply."""
        with self.cond:
            self.asked += 1
            mine = self.asked
            self.cond.notify_all()
            return self.cond.wait_for(lambda: self.done >= mine, timeout)

    def run_forever(self, stop):
        while not stop.is_set():
            with self.cond:
                self.cond.wait_for(lambda: self.done < self.asked, 0.25)
                round_number = self.asked
            try:
                self.deliver_due()
            except Exception:
                logging.exception("sending mail failed")
            with self.cond:
                self.done = round_number
                self.cond.notify_all()

    def deliver_due(self):
        db = self.app.db
        with db.lock:
            due = db.all("SELECT id FROM mail WHERE gave_up = 0 AND next_try <= ? ORDER BY id",
                         self.app.clock.now())
        for item in due:
            self._deliver(item["id"])

    def _deliver(self, mail_id):
        db, now = self.app.db, self.app.clock.now()
        with db.transaction():
            row = db.one("SELECT * FROM mail WHERE id = ? AND gave_up = 0", mail_id)
            if row is None:
                return
            if row["kind"] in TIED_TO_TRIP and db.one(
                    "SELECT 1 FROM trips WHERE id = ? AND starts_at <= ?", row["trip_id"], now):
                db.run("UPDATE mail SET gave_up = 1, last_error = ? WHERE id = ?",
                       "not sent before the trip started", mail_id)
                return
            expired = now > row["queued_at"] + self.app.config["mail_retry_hours"] * HOUR
            if row["attempts"] and expired:
                db.run("UPDATE mail SET gave_up = 1 WHERE id = ?", mail_id)
                return
        message = {"to": row["recipient"], "subject": row["subject"], "body": row["body"],
                   "kind": row["kind"], "reply_to": json.loads(row["reply_to"])}
        try:
            self.sender.send(f"{row['id']:010d}-{row['uid']}", message)
        except Exception as error:
            logging.error("could not send %s mail number %s: %s", row["kind"], mail_id, error)
            wait = min(60 * 2 ** min(row["attempts"], 6), HOUR)
            with db.transaction():
                db.run("UPDATE mail SET attempts = attempts + 1, last_error = ?, next_try = ?"
                       " WHERE id = ?", str(error)[:300] or type(error).__name__, now + wait, mail_id)
        else:
            with db.transaction():
                db.run("DELETE FROM mail WHERE id = ?", mail_id)

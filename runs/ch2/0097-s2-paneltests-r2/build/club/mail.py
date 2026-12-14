"""Sending email: the senders, and the thread that works through the queue.

To use a real mail service, write a class like OutboxSender (a `send` method, raising on failure)
and set MAIL_SENDER=package.module:ClassName. Nothing else changes.
"""
import importlib
import json
import logging
import os
import threading
import time
from datetime import timedelta

from .clock import parse, stamp
from .config import ConfigError


class OutboxSender:
    """Writes each email to DATA_DIR/outbox/ as a JSON file."""

    immediate = True  # quick enough that requests wait for it

    def __init__(self, data_dir):
        self.data_dir = data_dir

    def send(self, message, mail_id):
        folder = os.path.join(self.data_dir, "outbox")
        os.makedirs(folder, exist_ok=True)
        # Named after the queue entry, so sending again after a crash overwrites, not duplicates.
        path = os.path.join(folder, f"{mail_id:08d}.json")
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(message, f, ensure_ascii=False, indent=2)
        os.replace(path + ".tmp", path)


def load_sender(spec, data_dir):
    if spec == "outbox":
        return OutboxSender(data_dir)
    try:
        module, name = spec.split(":")
        return getattr(importlib.import_module(module), name)(data_dir)
    except Exception as error:
        raise ConfigError(f"MAIL_SENDER {spec!r} is not 'outbox' or 'module:ClassName': {error}")


class Delivery(threading.Thread):
    """Sends queued mail, outside the application lock, retrying failures."""

    LONGEST_WAIT = 60  # seconds between attempts

    def __init__(self, app, sender):
        super().__init__(daemon=True, name="mail")
        self.app, self.sender = app, sender
        self.condition = threading.Condition()
        self.asked = self.done = 0
        self.stopping = False
        self.retry_at = {}  # mail id -> time.monotonic()

    def kick(self, wait=False):
        with self.condition:
            self.asked += 1
            target = self.asked
            self.condition.notify_all()
            if wait and getattr(self.sender, "immediate", False):
                self.condition.wait_for(lambda: self.done >= target, timeout=2)

    def stop(self):
        with self.condition:
            self.stopping = True
            self.condition.notify_all()
        self.join(10)

    def run(self):
        while True:
            with self.condition:
                self.condition.wait_for(lambda: self.stopping or self.asked > self.done, 0.2)
                if self.stopping:
                    return
                asked = self.asked
            try:
                self.send_due()
            except Exception:
                logging.exception("mail delivery failed")
            with self.condition:
                self.done = asked
                self.condition.notify_all()

    def send_due(self):
        for mail_id in self.due():
            with self.app.lock:
                # Looked up one at a time: an earlier send is slow enough for this to have gone.
                row = self.app.db.one(
                    "SELECT mail.*, members.email AS current_address FROM mail "
                    "LEFT JOIN members ON members.id = mail.member_id WHERE mail.id = ?", mail_id)
            if row is None:
                continue
            message = {"to": row["current_address"] or row["to_address"], "subject": row["subject"],
                       "body": row["body"], "kind": row["kind"],
                       "reply_to": json.loads(row["reply_to"])}
            try:
                self.sender.send(message, mail_id)
            except Exception as error:
                logging.warning("mail %s (%s) not sent: %s", mail_id, row["kind"], error)
                delay = min(2 ** min(row["attempts"], 10), self.LONGEST_WAIT)
                self.retry_at[mail_id] = time.monotonic() + delay
                with self.app.lock:
                    self.app.db.run(
                        "UPDATE mail SET attempts = attempts + 1, last_attempt_at = ? "
                        "WHERE id = ?", stamp(self.app.clock.now()), mail_id)
            else:
                self.retry_at.pop(mail_id, None)
                if row["attempts"]:
                    self.retry_at.clear()  # the service is back: try the others now
                with self.app.lock:
                    self.app.db.run("DELETE FROM mail WHERE id = ?", mail_id)

    def due(self):
        """Give up on what is too old, and return the ids to try now."""
        with self.app.lock:
            now = self.app.clock.now()
            keep_for = timedelta(hours=self.app.config["mail_retry_hours"])
            due = []
            for row in self.app.db.all("SELECT * FROM mail WHERE gave_up = 0 ORDER BY id"):
                expired = row["expires_at"] and now >= parse(row["expires_at"])
                too_old = row["attempts"] and now - parse(row["created_at"]) >= keep_for
                if expired or too_old:
                    self.app.db.run("UPDATE mail SET gave_up = 1 WHERE id = ?", row["id"])
                elif (time.monotonic() >= self.retry_at.get(row["id"], 0)
                      # the clock has moved on since the last try
                      or now - parse(row["last_attempt_at"]) >= timedelta(seconds=60)):
                    due.append(row["id"])
            return due


def failures(db):
    """Mail that has not gone. No bodies: a login link must not be readable by anyone else."""
    rows = db.all("SELECT mail.*, members.email AS current_address FROM mail "
                  "LEFT JOIN members ON members.id = mail.member_id "
                  "WHERE attempts > 0 OR gave_up = 1 ORDER BY mail.id")
    return [{"to": row["current_address"] or row["to_address"], "subject": row["subject"],
             "kind": row["kind"], "at": row["created_at"], "attempts": row["attempts"],
             "status": "gave_up" if row["gave_up"] else "retrying"} for row in rows]

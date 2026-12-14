"""The mail queue and its delivery.

Every email is first saved in the database, in the same transaction as the change
that caused it, and delivered afterwards. So a change is never lost because mail
is down, and nothing is sent for a change that did not happen.
"""
import importlib
import json
import logging
import os
import threading
import time
import uuid
from datetime import timedelta

from . import templates
from .clock import from_iso, to_iso

# Kinds that are pointless, or misleading, once the walk has begun.
NOT_AFTER_START = ("reminder", "place_free", "place_offered")


class OutboxSender:
    """Writes each email as a JSON file in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.folder = os.path.join(data_dir, "outbox")

    def send(self, name, message):
        os.makedirs(self.folder, exist_ok=True)
        partial = os.path.join(self.folder, f".{name}.part")
        with open(partial, "w", encoding="utf-8") as handle:
            json.dump(message, handle, ensure_ascii=False)
        os.replace(partial, os.path.join(self.folder, f"{name}.json"))


SENDERS = {"outbox": OutboxSender}


def make_sender(setting, data_dir):
    """MAIL_SENDER is 'outbox', or 'module:Class' for another service.

    The class is made with the data folder, and needs send(name, message), which
    raises if the message could not be sent. `name` is the same on every retry.
    It should use a time-out, so that one stuck send cannot hold up the rest.
    """
    setting = setting or "outbox"
    if setting in SENDERS:
        return SENDERS[setting](data_dir)
    module, colon, name = setting.partition(":")
    if not colon:
        raise ValueError(f"MAIL_SENDER {setting!r} is not 'outbox' or 'module:Class'")
    return getattr(importlib.import_module(module), name)(data_dir)


class Mailbox:
    """Puts mail in the queue, and takes out-of-date mail back out."""

    def __init__(self, db, config, fallback_contact):
        self.db = db
        self.config = config
        self.fallback_contact = fallback_contact

    def club_contact(self):
        return self.config.club_contact or self.fallback_contact

    def queue(self, kind, values, now, *, topic, to_member=None, to_address=None,
              about=None, trip=None):
        subject, body = templates.render(kind, values)
        trip_id = trip["id"] if trip else None
        # A newer message on the same subject replaces one that has not gone yet.
        if topic in ("place", "offer", "time", "reminder") and about is not None:
            self.discard(topic=topic, about=about, trip_id=trip_id)
        cursor = self.db.run(
            "INSERT INTO mail (created_at, file_name, kind, topic, to_member, to_address,"
            " about_member, trip_id, time_version, subject, body)"
            " VALUES (?, '', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            to_iso(now), kind, topic, to_member, to_address, about, trip_id,
            trip["time_version"] if trip else None, subject, body,
        )
        self.db.run("UPDATE mail SET file_name = ? WHERE id = ?",
                    f"{cursor.lastrowid:08d}-{uuid.uuid4().hex[:8]}", cursor.lastrowid)

    def discard(self, *, topic=None, about=None, trip_id=None, to_member=None):
        """Drop unsent mail matching everything given."""
        wanted = {"topic": topic, "about_member": about, "trip_id": trip_id, "to_member": to_member}
        wanted = {column: value for column, value in wanted.items() if value is not None}
        if not wanted:
            raise ValueError("refusing to discard all mail")
        where = " AND ".join(f"{column} = ?" for column in wanted)
        self.db.run(
            "UPDATE mail SET state = 'discarded', body = ''"
            f" WHERE state IN ('pending', 'failed') AND {where}",
            *wanted.values(),
        )

    def address_of(self, row):
        if row["to_member"] is None:
            return row["to_address"]
        member = self.db.one("SELECT email FROM members WHERE id = ?", row["to_member"])
        return member["email"] if member else None

    def reply_to(self, trip_id):
        rows = self.db.all(
            "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id"
            " WHERE c.trip_id = ? AND m.active = 1 ORDER BY m.id", trip_id)
        return [row["email"] for row in rows] or [self.club_contact()]

    def failures(self):
        rows = self.db.all(
            "SELECT * FROM mail WHERE state = 'failed' OR (state = 'pending' AND attempts > 0)"
            " ORDER BY id")
        return [
            {"to": self.address_of(row), "subject": row["subject"], "kind": row["kind"],
             "reason": row["error"], "at": row["created_at"],
             "retrying": row["state"] == "pending"}
            for row in rows
        ]


class Delivery(threading.Thread):
    """The one thread that sends mail. A slow mail service never holds the database lock."""

    LONGEST_WAIT = 60

    def __init__(self, db, mailbox, clock, sender):
        super().__init__(daemon=True, name="mail")
        self.db, self.mailbox, self.clock, self.sender = db, mailbox, clock, sender
        self._wake = threading.Event()
        self._done = threading.Condition()
        self._asked = self._finished = 0
        self._retry = {}  # mail id -> (monotonic time of next try, club time of last try)

    def flush(self, timeout=2.0):
        """Wait, briefly, for everything queued so far to have had a try."""
        with self._done:
            self._asked += 1
            ticket = self._asked
            self._wake.set()
            self._done.wait_for(lambda: self._finished >= ticket, timeout)

    def run(self):
        while True:
            self._wake.wait(0.25)
            self._wake.clear()
            with self._done:
                ticket = self._asked
            try:
                self.deliver_pending()
            except Exception:
                logging.exception("mail delivery failed")
            with self._done:
                self._finished = ticket
                self._done.notify_all()

    def deliver_pending(self):
        for row in self.db.all("SELECT id FROM mail WHERE state = 'pending' ORDER BY id"):
            try:
                self._deliver(row["id"])
            except Exception:
                logging.exception("could not deal with mail %s", row["id"])

    def _deliver(self, mail_id):
        with self.db.lock:
            row = self.db.one("SELECT * FROM mail WHERE id = ? AND state = 'pending'", mail_id)
            if row is None:
                return
            now = self.clock.now()
            if self._given_up(row, now):
                return
            if mail_id in self._retry:
                due, last = self._retry[mail_id]
                if time.monotonic() < due and abs(now - last) < timedelta(seconds=self.LONGEST_WAIT):
                    return
            message = {"to": self.mailbox.address_of(row), "subject": row["subject"],
                       "body": row["body"], "kind": row["kind"]}
            if row["trip_id"] is not None:
                message["reply_to"] = self.mailbox.reply_to(row["trip_id"])

        try:
            self.sender.send(row["file_name"], message)
        except Exception as error:
            logging.error("could not send mail %s (%s): %s", mail_id, row["kind"], error)
            wait = min(2 ** min(row["attempts"], 10), self.LONGEST_WAIT)
            self._retry[mail_id] = (time.monotonic() + wait, now)
            # The login link is in the body only, so this reason is safe to show.
            reason = str(error).replace(message["body"], "")[:300] or type(error).__name__
            self.db.run("UPDATE mail SET attempts = attempts + 1, error = ? WHERE id = ?",
                        reason, mail_id)
            return
        self._retry.pop(mail_id, None)
        # Even if it was discarded while being sent, it did go.
        self.db.run("UPDATE mail SET state = 'sent', body = '' WHERE id = ?", mail_id)

    def _given_up(self, row, now):
        reason = None
        if row["kind"] in NOT_AFTER_START:
            trip = self.db.one("SELECT starts_at FROM trips WHERE id = ?", row["trip_id"])
            if now >= from_iso(trip["starts_at"]):
                reason = "the walk started before it could be sent"
        age = now - from_iso(row["created_at"])
        if reason is None and row["attempts"] and age >= timedelta(hours=self.mailbox.config.mail_retry_hours):
            reason = row["error"]
        if reason is None:
            return False
        self._retry.pop(row["id"], None)
        self.db.run("UPDATE mail SET state = 'failed', body = '', error = ? WHERE id = ?",
                    reason, row["id"])
        return True

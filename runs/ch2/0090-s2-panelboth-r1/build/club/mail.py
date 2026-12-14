"""Outgoing mail: queued inside the change that causes it, delivered by a background thread.

A mail service being down therefore never loses a booking. To use a real service set
MAIL_SENDER to an importable module with `send(message)`; raising means "try again".
"""
import importlib
import json
import logging
import os
import threading
import time
import uuid
from datetime import timedelta

from . import clock
from .context import unit_of_work


class OutboxSender:
    """The default: one JSON file per email in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.folder = os.path.join(data_dir, "outbox")
        os.makedirs(self.folder, exist_ok=True)

    def send(self, message, name):
        # Written aside and renamed, so a reader never sees half a file. The name is
        # fixed per email, so sending again after a crash does not make a second one.
        partial = os.path.join(self.folder, "." + name + ".part")
        with open(partial, "w", encoding="utf-8") as handle:
            json.dump(message, handle)
        os.replace(partial, os.path.join(self.folder, name + ".json"))


class ModuleSender:
    def __init__(self, module_name):
        self.send_message = importlib.import_module(module_name).send
        if not callable(self.send_message):
            raise TypeError("%s.send is not a function" % module_name)

    def send(self, message, name):
        self.send_message(message)


def queue(tx, kind, recipient, values, member_id=None, about_id=None, trip_id=None,
          reply_to=None, expires_at=None):
    subject, body = tx.templates.render(kind, values)
    cursor = tx.run(
        "INSERT INTO mail (uid, recipient, member_id, about_id, trip_id, kind, subject, body,"
        " reply_to, created_at, expires_at, next_attempt_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        uuid.uuid4().hex, recipient, member_id, about_id, trip_id, kind, subject, body,
        json.dumps(reply_to) if reply_to else None, tx.now, expires_at, tx.now)
    tx.mail_ids.append(cursor.lastrowid)


def withdraw(tx, kinds, trip_id=None, member_id=None):
    """Stop unsent mail that is out of date. Failed attempts stay on the failure list."""
    where = "kind IN (%s) AND gave_up = 0" % ",".join("?" * len(kinds))
    args = list(kinds)
    for column, value in (("trip_id", trip_id), ("member_id", member_id)):
        if value is not None:
            where += " AND %s = ?" % column
            args.append(value)
    tx.run("UPDATE mail SET gave_up = 1 WHERE attempts > 0 AND " + where, *args)
    tx.run("DELETE FROM mail WHERE attempts = 0 AND " + where, *args)


def failures(tx, include_body=False):
    found = []
    for row in tx.all("SELECT * FROM mail WHERE attempts > 0 ORDER BY id"):
        entry = {"to": row["recipient"], "subject": row["subject"], "kind": row["kind"],
                 "created_at": row["created_at"], "attempts": row["attempts"],
                 "last_error": row["last_error"], "gave_up": bool(row["gave_up"])}
        if include_body:
            entry.update(body=row["body"], member_id=row["member_id"], trip_id=row["trip_id"],
                         reply_to=json.loads(row["reply_to"]) if row["reply_to"] else [])
        found.append(entry)
    return found


class Delivery:
    """The thread that sends queued mail, and retries what fails."""

    def __init__(self, app, sender):
        self.app = app
        self.sender = sender
        self.local = isinstance(sender, OutboxSender)
        self.wake = threading.Event()
        self.attempted = threading.Condition(app.db.lock)

    def start(self):
        threading.Thread(target=self._loop, daemon=True, name="mail").start()

    def wait_for(self, mail_ids, timeout=1.0):
        """Give new mail a moment to go before the request that caused it is answered."""
        if not mail_ids:
            return
        self.wake.set()
        sql = ("SELECT 1 FROM mail WHERE attempts = 0 AND gave_up = 0 AND id IN (%s)"
               % ",".join("?" * len(mail_ids)))
        deadline = time.monotonic() + timeout
        with self.attempted:
            while self.app.db.connection.execute(sql, mail_ids).fetchone():
                left = deadline - time.monotonic()
                if left <= 0:
                    return
                self.attempted.wait(left)

    def _loop(self):
        while True:
            self.wake.wait(0.25)
            self.wake.clear()
            try:
                self.deliver_due()
            except Exception:
                logging.exception("Mail delivery stopped early; it will carry on")

    def deliver_due(self):
        with unit_of_work(self.app) as tx:
            due = [row["id"] for row in tx.all(
                "SELECT id FROM mail WHERE gave_up = 0 AND (attempts = 0 OR next_attempt_at <= ?)"
                " ORDER BY id",
                tx.now)]
        for mail_id in due:
            self._deliver(mail_id)

    def _deliver(self, mail_id):
        with unit_of_work(self.app) as tx:
            row = tx.one("SELECT * FROM mail WHERE id = ? AND gave_up = 0", mail_id)
            if row is None:
                return
            retry_window = timedelta(hours=self.app.settings.mail_retry_hours)
            too_old = row["attempts"] and tx.time > clock.parse(row["created_at"]) + retry_window
            expired = row["expires_at"] and tx.now >= row["expires_at"]
            if expired and not row["attempts"]:
                tx.run("DELETE FROM mail WHERE id = ?", mail_id)
                return
            if expired or too_old:
                tx.run("UPDATE mail SET gave_up = 1 WHERE id = ?", mail_id)
                return

        message = {"to": row["recipient"], "subject": row["subject"], "body": row["body"],
                   "kind": row["kind"]}
        if row["reply_to"]:
            message["reply_to"] = json.loads(row["reply_to"])
        error = None
        try:
            self.sender.send(message, row["uid"])  # outside the lock: this may be slow
        except Exception as problem:
            error = "%s: %s" % (type(problem).__name__, problem)
            logging.warning("Could not send %r mail: %s", row["kind"], error)

        with unit_of_work(self.app) as tx:
            if error is None:
                tx.run("DELETE FROM mail WHERE id = ?", mail_id)
            else:
                attempts = row["attempts"] + 1
                wait = timedelta(minutes=min(2 ** min(attempts - 1, 6), 60))
                tx.run("UPDATE mail SET attempts = ?, last_error = ?, next_attempt_at = ?,"
                       " gave_up = MAX(gave_up, ?) WHERE id = ?",
                       attempts, error, clock.stamp(tx.time + wait),
                       int(self.app.settings.mail_retry_hours == 0), mail_id)
            self.attempted.notify_all()

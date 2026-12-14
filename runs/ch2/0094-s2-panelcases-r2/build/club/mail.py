"""Outgoing mail: a queue in the database, and a swappable way of sending it.

MAIL_SENDER is "outbox" (write files, the default) or "module:ClassName" for a
class that is constructed with the data folder and has send(message, ref),
raising an exception if the message could not be sent.
"""
import importlib
import json
import logging
import os
import secrets
import threading

from . import wording
from .clock import local_text
from .store import Op

RETRY_DELAYS = (60, 300, 1800)   # then hourly
RETRY_FOR = 24 * 3600
log = logging.getLogger("club")


class OutboxSender:
    """One JSON file per email in DATA_DIR/outbox/."""
    instant = True   # requests may wait for it

    def __init__(self, data_dir):
        self.outbox = os.path.join(data_dir, "outbox")
        self.scratch = os.path.join(data_dir, "tmp")
        os.makedirs(self.outbox, exist_ok=True)
        os.makedirs(self.scratch, exist_ok=True)

    def send(self, message, ref):
        # The same mail always has the same name, so a repeat after a crash
        # overwrites the file instead of sending twice.
        part = os.path.join(self.scratch, ref + ".json")
        with open(part, "w", encoding="utf-8") as handle:
            json.dump(message, handle, ensure_ascii=False, indent=2)
        os.replace(part, os.path.join(self.outbox, ref + ".json"))


def make_sender(name, data_dir):
    if name == "outbox":
        return OutboxSender(data_dir)
    module, colon, cls = name.partition(":")
    if not colon:
        raise ValueError(f"unknown MAIL_SENDER {name!r}")
    return getattr(importlib.import_module(module), cls)(data_dir)


def queue(op, kind, member_id, trip=None, expires_at=None, **fields):
    """Add a mail to the queue, as part of the current transaction."""
    member = op.one("SELECT name FROM members WHERE id=?", member_id)
    fields.setdefault("first_name", (member["name"].split() or [""])[0])
    if trip is not None:
        fields.setdefault("trip", trip["title"])
        fields.setdefault("when", local_text(trip["starts_at"], op.config.zone))
        fields.setdefault("details", trip["details"])
    subject, body = wording.render(kind, **fields)
    op.run("INSERT INTO mail (ref, member_id, trip_id, version, kind, subject, body,"
           " next_attempt, expires_at) VALUES (?,?,?,?,?,?,?,?,?)",
           secrets.token_hex(6), member_id,
           trip["id"] if trip is not None else None,
           trip["version"] if trip is not None else None,
           kind, subject, body, op.now, expires_at)


def _useless(op, mail):
    """Whether there is no longer any point in sending this mail."""
    if mail["expires_at"] is not None and op.now >= mail["expires_at"]:
        return True
    if not op.one("SELECT active FROM members WHERE id=?", mail["member_id"])["active"]:
        return True
    kind = mail["kind"]
    if kind not in ("reminder", "offer", "free_place", "late_dropout", "late_accept"):
        return False
    trip = op.one("SELECT * FROM trips WHERE id=?", mail["trip_id"])
    if trip["cancelled"] or trip["version"] != mail["version"] or op.now >= trip["starts_at"]:
        return True
    if kind.startswith("late_"):
        return False
    booking = op.one("SELECT * FROM bookings WHERE trip_id=? AND member_id=?",
                     trip["id"], mail["member_id"])
    if booking is None:
        return True
    if kind == "reminder":
        return booking["status"] != "going"
    if kind == "offer":
        return booking["offer_until"] is None
    return booking["status"] != "waiting"


class Mailer:
    """Sends what is queued, on its own thread so a slow mail service blocks nothing."""

    def __init__(self, store, config, clock, sender):
        self.store, self.config, self.clock, self.sender = store, config, clock, sender
        self._cond = threading.Condition()
        self._wanted = self._done = 0

    def start(self):
        threading.Thread(target=self._loop, name="mailer", daemon=True).start()

    def nudge(self, wait=False):
        """Ask for a sending pass, optionally waiting a moment for it to finish."""
        with self._cond:
            self._wanted += 1
            mine = self._wanted
            self._cond.notify_all()
            if wait and getattr(self.sender, "instant", False):
                self._cond.wait_for(lambda: self._done >= mine, timeout=2)

    def _loop(self):
        while True:
            with self._cond:
                self._cond.wait_for(lambda: self._wanted > self._done, timeout=0.5)
                serving = self._wanted
            try:
                self._send_due()
            except Exception:
                log.exception("Sending mail failed")
            with self._cond:
                self._done = serving
                self._cond.notify_all()

    def _send_due(self):
        with self.store.transaction() as con:
            op = Op(con, self.config, self.clock.now())
            due = [row["id"] for row in op.all(
                "SELECT id FROM mail WHERE status='pending' AND next_attempt<=? ORDER BY id",
                op.now)]
        for mail_id in due:
            self._send_one(mail_id)

    def _send_one(self, mail_id):
        with self.store.transaction() as con:
            op = Op(con, self.config, self.clock.now())
            mail = op.one("SELECT * FROM mail WHERE id=?", mail_id)
            if _useless(op, mail):
                status = "dropped" if mail["first_failed"] is None else "abandoned"
                op.run("UPDATE mail SET status=? WHERE id=?", status, mail_id)
                return
            message = self._message(op, mail)
        try:
            self.sender.send(message, f"{mail_id:08d}-{mail['ref']}")
        except Exception as exc:
            log.error("Mail %s (%s) could not be sent: %r", mail_id, mail["kind"], exc)
            self._failed(mail_id, repr(exc))
        else:
            with self.store.transaction() as con:
                con.execute("UPDATE mail SET status='sent' WHERE id=?", (mail_id,))

    def _message(self, op, mail):
        to = op.one("SELECT email FROM members WHERE id=?", mail["member_id"])["email"]
        message = {"to": to, "subject": mail["subject"], "body": mail["body"],
                   "kind": mail["kind"]}
        if mail["trip_id"] is not None:
            contacts = op.all("SELECT m.email FROM contacts c JOIN members m ON m.id=c.member_id"
                              " WHERE c.trip_id=? ORDER BY m.id", mail["trip_id"])
            message["reply_to"] = ([row["email"] for row in contacts]
                                   or [op.config.club_contact])
        return message

    def _failed(self, mail_id, error):
        with self.store.transaction() as con:
            op = Op(con, self.config, self.clock.now())
            mail = op.one("SELECT * FROM mail WHERE id=?", mail_id)
            attempts = mail["attempts"] + 1
            first = op.now if mail["first_failed"] is None else mail["first_failed"]
            delay = RETRY_DELAYS[attempts - 1] if attempts <= len(RETRY_DELAYS) else 3600
            status = "pending" if op.now + delay <= first + RETRY_FOR else "abandoned"
            op.run("UPDATE mail SET status=?, attempts=?, first_failed=?, last_error=?,"
                   " next_attempt=? WHERE id=?",
                   status, attempts, first, error, op.now + delay, mail_id)

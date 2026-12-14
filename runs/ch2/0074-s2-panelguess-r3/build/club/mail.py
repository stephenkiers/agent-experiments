"""Outgoing mail: a queue in the database, delivery with retries, and senders.

Mail is queued in the same transaction as the change it reports, so a change is
never lost because mail is down. MAIL_SENDER chooses how it is delivered:
"outbox" (default) writes JSON files; "module:function" calls your own
function(message) with a dict, which should raise if the mail cannot be sent.
"""

import importlib
import json
import logging
import os
import secrets
import threading

from . import templates

RETRY_SOON, RETRY_LATER = 5 * 60, 60 * 60
SOON_FOR, GIVE_UP_AFTER = 60 * 60, 24 * 60 * 60

# Status news that a newer message about the same trip makes out of date.
STATUS_KINDS = ("signed_up", "waiting", "guest_changed", "dropped_out", "promoted",
                "offer", "offer_ended")


class OutboxSender:
    instant = True  # cheap enough to send before replying to a request

    def __init__(self, data_dir):
        self.folder = os.path.join(data_dir, "outbox")

    def __call__(self, message):
        os.makedirs(self.folder, exist_ok=True)
        # The name is fixed per message, so a resend after a crash overwrites.
        path = os.path.join(self.folder, message["id"] + ".json")
        content = {k: v for k, v in message.items() if k != "id"}
        temporary = path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as f:
            json.dump(content, f, ensure_ascii=False, indent=2)
        os.replace(temporary, path)


def make_sender(name, data_dir):
    if name in ("", "outbox"):
        return OutboxSender(data_dir)
    module, _, function = name.partition(":")
    if not function:
        raise ValueError("MAIL_SENDER must be 'outbox' or 'module:function'")
    return getattr(importlib.import_module(module), function)


class Mailer:
    def __init__(self, app, sender):
        self.app = app
        self.sender = sender
        self.instant = getattr(sender, "instant", False)
        self.wake = threading.Event()
        self._sending = threading.Lock()

    def queue(self, kind, values, member=None, address=None, trip=None,
              expires_at=None, token_hash=None):
        """Call inside a transaction."""
        app = self.app
        if member is not None:
            values = {"name": member["name"], **values}
        if trip is not None:
            values = {"trip": trip["title"], "when": app.clock.local_long(trip["starts_at"]),
                      **values}
            expires_at = expires_at or trip["starts_at"]
        subject, body = templates.render(kind, values)
        member_id = member["id"] if member is not None else None
        if trip is not None and member is not None and kind in STATUS_KINDS:
            marks = ",".join("?" * len(STATUS_KINDS))
            app.run(
                f"UPDATE mail SET state = 'dropped' WHERE state = 'pending' AND attempts > 0"
                f" AND trip_id = ? AND member_id = ? AND kind IN ({marks})",
                trip["id"], member_id, *STATUS_KINDS)
        app.run(
            "INSERT INTO mail (uid, kind, member_id, address, subject, body, trip_id,"
            " starts_at, expires_at, token_hash) VALUES (?,?,?,?,?,?,?,?,?,?)",
            secrets.token_hex(4), kind, member_id, address, subject, body,
            trip["id"] if trip is not None else None,
            trip["starts_at"] if trip is not None else None, expires_at, token_hash)

    def nudge(self):
        """Send what is due now, without making anyone wait on a slow service."""
        if self.instant:
            try:
                self.deliver_due()
            except Exception:  # the change is saved; the timer will try again
                logging.exception("mail delivery failed")
        else:
            self.wake.set()

    def run_forever(self, stop):
        while not stop.is_set():
            self.wake.wait(0.5)
            self.wake.clear()
            try:
                self.deliver_due()
            except Exception:
                logging.exception("mail delivery failed")

    def deliver_due(self):
        with self._sending:
            with self.app.lock:
                due = [row["id"] for row in self.app.all(
                    "SELECT id FROM mail WHERE state = 'pending' AND next_attempt <= ?"
                    " ORDER BY id", self.app.clock.now())]
            for mail_id in due:
                self._deliver(mail_id)

    def _deliver(self, mail_id):
        app = self.app
        with app.transaction():
            row = app.one("SELECT * FROM mail WHERE id = ? AND state = 'pending'", mail_id)
            if row is None:
                return
            if not self._still_wanted(row):
                self._drop(row)
                return
            message = self._message(row)
        try:
            self.sender(message)
        except Exception as error:
            logging.error("could not send mail %s (%s): %s", mail_id, row["kind"], error)
            with app.transaction():
                self._failed(row, str(error) or type(error).__name__)
            return
        with app.transaction():
            # The body is cleared so login links do not linger in the database.
            app.run("UPDATE mail SET state = 'sent', body = '' WHERE id = ?", mail_id)

    def _message(self, row):
        app = self.app
        if row["member_id"] is not None:
            to = app.one("SELECT email FROM members WHERE id = ?", row["member_id"])["email"]
        else:
            to = row["address"]
        message = {"id": f"{row['id']:08d}-{row['uid']}", "to": to, "subject": row["subject"],
                   "body": row["body"], "kind": row["kind"]}
        if row["trip_id"] is not None:
            replies = [r["email"] for r in app.all(
                "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id"
                " WHERE c.trip_id = ? ORDER BY m.id", row["trip_id"])]
            if not replies and app.settings["club_contact"]:
                replies = [app.settings["club_contact"]]
            if replies:
                message["reply_to"] = replies
        return message

    def _still_wanted(self, row):
        app = self.app
        if row["expires_at"] is not None and app.clock.now() >= row["expires_at"]:
            return False
        if row["member_id"] is not None and not app.one(
                "SELECT 1 FROM members WHERE id = ? AND active = 1", row["member_id"]):
            return False
        kind = row["kind"]
        if kind == "login":
            return bool(app.one("SELECT 1 FROM login_tokens WHERE hash = ?", row["token_hash"]))
        if kind not in ("reminder", "offer", "place_free", "place_free_guest"):
            return True
        booking = app.one(
            "SELECT b.*, t.starts_at, t.cancelled, t.places FROM bookings b"
            " JOIN trips t ON t.id = b.trip_id WHERE b.trip_id = ? AND b.member_id = ?",
            row["trip_id"], row["member_id"])
        if booking is None or booking["cancelled"]:
            return False
        if kind == "reminder":
            return booking["status"] == "going" and booking["starts_at"] == row["starts_at"]
        if kind == "offer":
            return booking["offer_expires"] is not None
        taken = app.one(
            "SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) AS n FROM bookings"
            " WHERE trip_id = ? AND status = 'going'", row["trip_id"])["n"]
        return booking["status"] == "waiting" and booking["places"] > taken

    def _drop(self, row):
        self.app.run("UPDATE mail SET state = 'dropped', body = '' WHERE id = ?", row["id"])
        if row["kind"] == "reminder":  # never sent, so it may be sent later
            self.app.run(
                "DELETE FROM reminders WHERE trip_id = ? AND member_id = ? AND starts_at = ?",
                row["trip_id"], row["member_id"], row["starts_at"])

    def _failed(self, row, error):
        now = self.app.clock.now()
        first = row["first_failed_at"] if row["first_failed_at"] is not None else now
        elapsed = now - first
        state = "failed" if elapsed >= GIVE_UP_AFTER else "pending"
        wait = RETRY_SOON if elapsed < SOON_FOR else RETRY_LATER
        self.app.run(
            "UPDATE mail SET state = CASE WHEN state = 'pending' THEN ? ELSE state END,"
            " attempts = attempts + 1, next_attempt = ?, first_failed_at = ?, last_error = ?"
            " WHERE id = ?",
            state, now + wait, first, error[:500], row["id"])

    def failures(self):
        labels = {"pending": "retrying", "failed": "gave_up", "dropped": "no_longer_needed"}
        rows = self.app.all(
            "SELECT m.*, COALESCE(p.email, m.address) AS recipient FROM mail m"
            " LEFT JOIN members p ON p.id = m.member_id"
            " WHERE m.attempts > 0 AND m.state != 'sent' ORDER BY m.id")
        return [{
            "id": r["id"], "to": r["recipient"], "subject": r["subject"], "kind": r["kind"],
            "trip_id": r["trip_id"], "attempts": r["attempts"], "status": labels[r["state"]],
            "first_failed_at": self.app.clock.local_short(r["first_failed_at"]),
            "error": r["last_error"],
        } for r in rows]

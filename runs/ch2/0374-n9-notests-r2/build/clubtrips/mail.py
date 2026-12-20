"""Queueing email with the change that caused it, and delivering it afterwards with retries.

A sender is any module with send(message), where message is a dict with `to`, `subject`,
`body`, `kind` and `reply_to`. It raises an exception if the message could not be sent.
"""
import importlib
import json
import logging
import os
import threading
import uuid

from . import wording
from .clock import HOUR, club_time
from .db import all_rows, one


class OutboxSender:
    """The default sender: one JSON file per email in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.folder = os.path.join(data_dir, "outbox")
        os.makedirs(self.folder, exist_ok=True)

    def send(self, message, file_name):
        path = os.path.join(self.folder, file_name)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(message, f, ensure_ascii=False, indent=2)
        os.replace(path + ".tmp", path)


class ModuleSender:
    """A sender supplied by the MAIL_SENDER environment variable."""

    def __init__(self, module_name):
        self.module = importlib.import_module(module_name)
        if not callable(getattr(self.module, "send", None)):
            raise ValueError(f"MAIL_SENDER module {module_name!r} has no send(message) function")

    def send(self, message, file_name):
        self.module.send(message)


class Mailer:
    def __init__(self, database, clock, config, data_dir, module_name=None):
        self.db = database
        self.clock = clock
        self.config = config
        self.sender = ModuleSender(module_name) if module_name else OutboxSender(data_dir)
        # Writing a file is quick, so requests wait for it. A real service is left to the
        # background thread, so that a slow one never holds up a sign-up.
        self.immediate = not module_name
        self._delivering = threading.Lock()

    def queue(self, conn, kind, member, trip=None, about_id=None, **fields):
        """Queue an email to a member (a row, or a dict with email, name and id)."""
        if trip is not None:
            zone = self.config["zone"]
            fields.setdefault("trip_title", trip["title"])
            fields.setdefault("starts_at", club_time(trip["starts_at"], zone))
            fields.setdefault("meeting_point", trip["meeting_point"] or "to be confirmed")
        fields["name"] = member["name"]
        subject, body = wording.render(kind, fields)
        now = self.clock.now()
        conn.execute(
            "INSERT INTO mail (file_name, recipient, subject, body, kind, reply_to, member_id,"
            " about_id, trip_id, trip_starts, next_attempt_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                f"{int(now)}-{uuid.uuid4().hex}.json", member["email"], subject, body, kind,
                json.dumps(self._reply_to(conn, trip)), member["id"], about_id,
                trip["id"] if trip is not None else None,
                trip["starts_at"] if trip is not None else None,
                now,
            ),
        )

    def readdress(self, conn, member_id, email):
        """Point a member's unsent mail at their new address, dropping unsent login links."""
        conn.execute("DELETE FROM mail WHERE member_id = ? AND kind = 'login'", (member_id,))
        conn.execute("UPDATE mail SET recipient = ? WHERE member_id = ?", (email, member_id))

    def discard_unsent(self, conn, trip_id, kind):
        """Drop mail still waiting to go that a later change has made untrue.

        Mail already given up on stays, so that organisers still see the failure.
        """
        conn.execute(
            "DELETE FROM mail WHERE trip_id = ? AND kind = ? AND next_attempt_at IS NOT NULL",
            (trip_id, kind),
        )

    def _reply_to(self, conn, trip):
        addresses = []
        if trip is not None:
            addresses = [row["email"] for row in all_rows(
                conn,
                "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id"
                " WHERE c.trip_id = ? AND m.active ORDER BY m.id",
                trip["id"],
            )]
        if not addresses and self.config["club_contact"]:
            addresses = [self.config["club_contact"]]
        return addresses

    def deliver_due(self):
        """Send everything that is due. A failure is kept and retried at growing intervals."""
        with self._delivering:
            with self.db.transaction() as conn:
                # Mail never yet tried goes even if the clock has since been moved back.
                ids = [r["id"] for r in all_rows(
                    conn,
                    "SELECT id FROM mail WHERE next_attempt_at IS NOT NULL AND"
                    " (next_attempt_at <= ? OR attempts = 0) ORDER BY id",
                    self.clock.now(),
                )]
            for mail_id in ids:
                self._deliver(mail_id)

    def _deliver(self, mail_id):
        with self.db.transaction() as conn:
            row = one(conn, "SELECT * FROM mail WHERE id = ?", mail_id)
            if row is None:
                return
            if self._out_of_date(conn, row):
                conn.execute("DELETE FROM mail WHERE id = ?", (mail_id,))
                if row["kind"] == "reminder":
                    conn.execute(
                        "DELETE FROM reminders WHERE trip_id = ? AND member_id = ?",
                        (row["trip_id"], row["member_id"]),
                    )
                return
        message = {
            "to": row["recipient"], "subject": row["subject"], "body": row["body"],
            "kind": row["kind"], "reply_to": json.loads(row["reply_to"]),
        }
        try:
            self.sender.send(message, row["file_name"])
        except Exception as e:
            logging.error("Could not send %s email (mail %s): %s", row["kind"], mail_id, e)
            self._failed(row, e)
        else:
            with self.db.transaction() as conn:
                conn.execute("DELETE FROM mail WHERE id = ?", (mail_id,))

    def _failed(self, row, error):
        now = self.clock.now()
        attempts = row["attempts"] + 1
        first = row["first_failed_at"] if row["first_failed_at"] is not None else now
        deadline = first + self.config["mail_retry_hours"] * HOUR
        wait = min(60 * 2 ** min(attempts - 1, 10), HOUR)
        retry_at = min(now + wait, deadline) if now < deadline else None
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE mail SET attempts = ?, first_failed_at = ?, last_error = ?,"
                " next_attempt_at = ? WHERE id = ?",
                (attempts, first, f"{type(error).__name__}: {error}"[:500], retry_at, row["id"]),
            )

    def _out_of_date(self, conn, row):
        """True if sending this now would mislead: things have changed since it was queued."""
        if row["member_id"] is not None:
            member = one(conn, "SELECT active FROM members WHERE id = ?", row["member_id"])
            if member is not None and not member["active"]:
                return True
        if row["kind"] not in ("reminder", "place_offered", "empty_place", "reopened"):
            return False
        trip = one(conn, "SELECT * FROM trips WHERE id = ?", row["trip_id"])
        if trip["cancelled"] or trip["starts_at"] <= self.clock.now():
            return True
        if trip["starts_at"] != row["trip_starts"]:
            return True
        if row["kind"] in ("empty_place", "reopened"):
            return False
        signup = one(
            conn, "SELECT * FROM signups WHERE trip_id = ? AND member_id = ?",
            trip["id"], row["member_id"],
        )
        if signup is None:
            return True
        if row["kind"] == "reminder":
            return signup["status"] != "going"
        return signup["status"] != "waiting" or not signup["offered"]

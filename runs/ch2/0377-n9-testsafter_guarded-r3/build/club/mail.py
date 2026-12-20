"""Queuing, sending and retrying mail.

Mail is queued in the database in the same transaction as the change it reports,
and sent by a background thread, so a broken mail service never loses a sign-up.
"""
import importlib
import json
import logging
import threading
from datetime import timedelta

from . import clock, wording
from .errors import StartupError

log = logging.getLogger("club")

DEFAULT_SENDER = "club.outbox_sender"
WAIT_SECONDS = 2  # how long a request waits for its own mail to be attempted


def load_sender(name):
    try:
        send = importlib.import_module(name or DEFAULT_SENDER).send
    except Exception as error:
        raise StartupError(f"MAIL_SENDER {name!r} could not be loaded: {error}")
    if not callable(send):
        raise StartupError(f"MAIL_SENDER {name!r} has no send(message) function.")
    return send


class Mailer:
    def __init__(self, app, sender_name):
        self.app = app
        self.send = load_sender(sender_name)
        self.is_default = not sender_name or sender_name == DEFAULT_SENDER
        self.attempted = threading.Condition(app.lock)
        self.wake = threading.Event()
        self.stopping = False
        self.thread = None
        self.request = threading.local()

    def queue(self, kind, to, values, reply_to=None, trip=None, member_id=None):
        """Call while holding the lock, inside the transaction making the change."""
        subject, body = wording.render(kind, values)
        message = {"to": to, "subject": subject, "body": body, "kind": kind}
        if reply_to is not None:
            message["reply_to"] = reply_to
        row = self.app.db.execute(
            "INSERT INTO mail (message, trip_id, member_id, trip_time, next_try_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (json.dumps(message), trip["id"] if trip else None, member_id,
             trip["starts_at"] if trip else None, self.app.now_text()))
        # A slow custom sender must not let login timing show who is a member.
        if self.is_default or kind != "login":
            getattr(self.request, "ids", []).append(row.lastrowid)

    def start_request(self):
        self.request.ids = []

    def finish_request(self):
        """After commit: send, and give this request's mail a moment to go."""
        ids = self.request.ids
        self.request.ids = []
        self.wake.set()
        if not ids or not self.thread:
            return
        marks = ",".join("?" * len(ids))
        with self.attempted:
            self.attempted.wait_for(lambda: not self.app.db.execute(
                f"SELECT 1 FROM mail WHERE id IN ({marks}) AND attempts = 0 AND retrying = 1",
                ids).fetchone(), WAIT_SECONDS)

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.stopping = True
        self.wake.set()
        if self.thread:
            self.thread.join(timeout=5)

    def _run(self):
        while not self.stopping:
            self.wake.wait(0.25)
            self.wake.clear()
            try:
                self.deliver_due()
            except Exception:
                log.exception("Sending mail failed")

    def deliver_due(self):
        with self.app.lock:
            due = self.app.db.execute(
                "SELECT * FROM mail WHERE retrying = 1 AND (attempts = 0 OR next_try_at <= ?)"
                " ORDER BY id", (self.app.now_text(),)).fetchall()
        for row in due:
            if self.stopping:
                return
            self._deliver(row)

    def _deliver(self, row):
        with self.app.lock:
            current = self.app.db.execute(
                "SELECT retrying FROM mail WHERE id = ?", (row["id"],)).fetchone()
            if not current or not current["retrying"]:
                return
            if row["attempts"] and self._out_of_date(row):
                with self.app.db:
                    self.app.db.execute("UPDATE mail SET retrying = 0 WHERE id = ?", (row["id"],))
                return
        error = None
        try:
            self.send(json.loads(row["message"]))  # outside the lock: may be slow
        except Exception as failure:
            error = f"{type(failure).__name__}: {failure}"
            log.warning("Could not send mail %s: %s", row["id"], error)
        with self.attempted:
            with self.app.db:
                if error is None:
                    self.app.db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
                else:
                    self._record_failure(row, error)
            self.attempted.notify_all()

    def _record_failure(self, row, error):
        config, now = self.app.config, self.app.clock.now()
        first = row["first_failed_at"] or clock.to_text(now)
        next_try = now + timedelta(minutes=config.mail_retry_minutes)
        retrying = next_try <= clock.parse(first) + timedelta(hours=config.mail_retry_hours)
        self.app.db.execute(
            "UPDATE mail SET attempts = attempts + 1, first_failed_at = ?, last_tried_at = ?,"
            " next_try_at = ?, error = ?, retrying = retrying AND ? WHERE id = ?",
            (first, clock.to_text(now), clock.to_text(next_try), error, retrying, row["id"]))

    def _out_of_date(self, row):
        """Late mail that would now be wrong is not retried."""
        kind = json.loads(row["message"])["kind"]
        if kind == "cancelled":  # the trip may have been reopened since
            return not self.app.db.execute(
                "SELECT 1 FROM trips WHERE id = ? AND cancelled = 1", (row["trip_id"],)).fetchone()
        if kind == "reopened":  # or cancelled again, moved, started or left
            return not self.app.db.execute(
                "SELECT 1 FROM trips t JOIN bookings b ON b.trip_id = t.id"
                " WHERE t.id = ? AND b.member_id = ? AND t.cancelled = 0"
                " AND t.starts_at = ? AND t.starts_at > ?",
                (row["trip_id"], row["member_id"], row["trip_time"],
                 self.app.now_text())).fetchone()
        if kind not in ("reminder", "offer"):
            return False
        status = "going" if kind == "reminder" else "waiting"
        return not self.app.db.execute(
            "SELECT 1 FROM trips t JOIN bookings b ON b.trip_id = t.id"
            " WHERE t.id = ? AND b.member_id = ? AND b.status = ? AND t.cancelled = 0"
            " AND t.starts_at = ? AND t.starts_at > ?",
            (row["trip_id"], row["member_id"], status, row["trip_time"],
             self.app.now_text())).fetchone()

    def failures(self):
        rows = self.app.db.execute(
            "SELECT * FROM mail WHERE first_failed_at IS NOT NULL ORDER BY id").fetchall()
        result = []
        for row in rows:
            message = json.loads(row["message"])
            result.append({
                "id": row["id"], "to": message["to"], "subject": message["subject"],
                "kind": message["kind"], "first_failed_at": row["first_failed_at"],
                "last_tried_at": row["last_tried_at"], "attempts": row["attempts"],
                "error": row["error"], "retrying": bool(row["retrying"])})
        return result

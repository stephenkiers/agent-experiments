"""The mail queue.

Mail is queued in the same transaction as the change it reports, then sent by a background thread.
So a sign-up is never lost, or held up for long, because the mail service is down.
"""
import json
import logging
import secrets
import threading
import time
from datetime import timedelta

from .clock import to_text

RETRY_FOR = timedelta(hours=24)
# Kinds that are pointless once the trip has started or been cancelled.
ONLY_BEFORE_TRIP = ("reminder", "place_free")


def queue(tx, member, kind, subject, body, trip_id=None, reply_to=()):
    message = {"id": f"{time.time_ns():020d}-{secrets.token_hex(4)}", "to": member["email"],
               "subject": subject, "body": body, "kind": kind}
    if reply_to:
        message["reply_to"] = list(reply_to)
    tx.run("INSERT INTO mail (id, member_id, trip_id, kind, message) VALUES (?, ?, ?, ?, ?)",
           message["id"], member["id"], trip_id, kind, json.dumps(message, ensure_ascii=False))


def withdraw(tx, where, *args):
    """Stop unsent mail that no longer applies. Mail that has already failed stays on the list."""
    tx.run(f"UPDATE mail SET retrying = 0 WHERE failed_at IS NOT NULL AND {where}", *args)
    tx.run(f"DELETE FROM mail WHERE failed_at IS NULL AND {where}", *args)


def readdress(tx, member_id, address):
    """A corrected address also applies to mail not yet sent."""
    for row in tx.all("SELECT id, message FROM mail WHERE member_id = ?", member_id):
        message = dict(json.loads(row["message"]), to=address)
        tx.run("UPDATE mail SET message = ? WHERE id = ?",
               json.dumps(message, ensure_ascii=False), row["id"])


def failures(tx):
    rows = tx.all("SELECT * FROM mail WHERE failed_at IS NOT NULL ORDER BY failed_at, id")
    result = []
    for row in rows:
        message = json.loads(row["message"])
        result.append({"id": row["id"], "to": message["to"], "subject": message["subject"],
                       "kind": row["kind"], "failed_at": row["failed_at"],
                       "attempts": row["attempts"], "error": row["error"],
                       "retrying": bool(row["retrying"])})
    return result


class Mailer:
    def __init__(self, store, send):
        self.store, self.send = store, send
        self._wake = threading.Event()
        self._progress = threading.Condition()

    def start(self):
        threading.Thread(target=self._run, name="mailer", daemon=True).start()

    def wake(self):
        self._wake.set()

    def wait_for_first_attempts(self, timeout):
        """Give newly queued mail a moment to go before the caller gets its reply."""
        self.wake()
        deadline = time.monotonic() + timeout
        with self._progress:
            while self._unattempted() and time.monotonic() < deadline:
                self._progress.wait(0.05)

    def _unattempted(self):
        with self.store.transaction() as tx:
            return tx.one("SELECT 1 FROM mail WHERE attempts = 0 AND retrying = 1") is not None

    def _run(self):
        while True:
            self._wake.wait(0.5)
            self._wake.clear()
            try:
                self.deliver_due()
            except Exception:
                logging.exception("mail delivery failed; will try again")

    def deliver_due(self):
        with self.store.transaction() as tx:
            due = [row["id"] for row in tx.all(
                "SELECT id FROM mail WHERE retrying = 1 AND "
                "(next_attempt_at IS NULL OR next_attempt_at <= ?) ORDER BY rowid", tx.now)]
        for mail_id in due:
            self._deliver(mail_id)
            with self._progress:
                self._progress.notify_all()

    def _deliver(self, mail_id):
        with self.store.transaction() as tx:
            row = tx.one("SELECT * FROM mail WHERE id = ? AND retrying = 1", mail_id)
            if row is None:
                return
            expired = row["failed_at"] and row["failed_at"] <= to_text(tx.moment - RETRY_FOR)
            stale = row["kind"] in ONLY_BEFORE_TRIP and tx.one(
                "SELECT 1 FROM trips WHERE id = ? AND (cancelled = 1 OR starts_at <= ?)",
                row["trip_id"], tx.now)
            if expired or stale:
                withdraw(tx, "id = ?", mail_id)
                return
        try:
            self.send(json.loads(row["message"]))  # outside the lock: it may be slow
            error = None
        except Exception as exception:
            error = f"{type(exception).__name__}: {exception}"[:500]
            logging.warning("could not send %s mail: %s", row["kind"], error)
        with self.store.transaction() as tx:
            if error is None:
                tx.run("DELETE FROM mail WHERE id = ?", mail_id)
                return
            # Wait 1, 2, 4, 8 ... minutes between tries, never more than an hour.
            wait = timedelta(minutes=min(2 ** min(row["attempts"], 6), 60))
            tx.run("UPDATE mail SET attempts = attempts + 1, error = ?, "
                   "failed_at = COALESCE(failed_at, ?), next_attempt_at = ? WHERE id = ?",
                   error, tx.now, to_text(tx.moment + wait), mail_id)

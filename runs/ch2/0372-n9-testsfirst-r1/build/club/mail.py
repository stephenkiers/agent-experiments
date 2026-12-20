"""Outgoing mail.

Mail is first stored in the database, in the same transaction as the change it
reports, so a sign-up is never lost and a notice is never forgotten. It is then
handed to a sender: the outbox folder, or the module named by MAIL_SENDER,
which has a send(message) function.
"""
import datetime as dt
import importlib
import json
import os
import threading

from . import clock, errors

RETRY_FOR = dt.timedelta(hours=24)
RETRY_AFTER_MINUTES = (1, 5, 15, 60)   # then every hour
PASSING = ("reminder", "offer", "place_free", "late_dropout", "reopened")


def outbox_sender(data_dir):
    def send(message):
        folder = os.path.join(data_dir, "outbox")
        os.makedirs(folder, exist_ok=True)
        # Named by mail id, so a repeat after a crash overwrites rather than duplicates.
        path = os.path.join(folder, f"{message['id']:010d}.json")
        content = {k: v for k, v in message.items() if k != "id"}
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(content, f, ensure_ascii=False, indent=1)
        os.replace(path + ".tmp", path)
    return send


class Mailer:
    def __init__(self, database, data_dir, module_name=None):
        self.db = database
        self.data_dir = data_dir
        if module_name:
            self.send = importlib.import_module(module_name).send
        else:
            self.send = outbox_sender(data_dir)
        self.immediate = not module_name   # writing a file cannot hang a request
        self._sending = threading.Lock()
        self._wake = threading.Event()
        self._stopped = False
        self._thread = None

    def queue(self, conn, to, subject, body, kind, reply_to, trip=None):
        # News only of use before a trip is dropped once it starts.
        useless_after = trip["starts_at"] if trip and kind in PASSING else None
        conn.execute(
            "INSERT INTO mail (recipient, subject, body, kind, reply_to, trip_id, useless_after,"
            " next_attempt) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (to, subject, body, kind, json.dumps(reply_to), trip and trip["id"], useless_after,
             clock.stamp(clock.now(self.data_dir))))

    def withdraw(self, conn, trip_id, kinds=PASSING):
        """A trip was cancelled, moved or put back on: unsent news about the old plan must not go."""
        old = f"trip_id = ? AND kind IN ({','.join('?' * len(kinds))})"
        args = (trip_id, *kinds)
        conn.execute(f"DELETE FROM mail WHERE {old} AND first_failed_at IS NULL", args)
        conn.execute(f"UPDATE mail SET retrying = 0, last_error = 'Not sent: the trip changed.'"
                     f" WHERE {old}", args)

    def nudge(self):
        """Call after committing: send now, or wake the sending thread."""
        if self.immediate:
            self.flush()
        else:
            self._wake.set()

    def flush(self):
        """Try everything that is due. The database is not held while sending."""
        with self._sending:
            now = clock.now(self.data_dir)
            with self.db.lock:
                due = self.db.conn.execute(
                    "SELECT * FROM mail WHERE retrying = 1 AND next_attempt <= ? ORDER BY id",
                    (clock.stamp(now),)).fetchall()
            for row in due:
                self._attempt(row, now)

    def _attempt(self, row, now):
        if row["useless_after"] and clock.stamp(now) >= row["useless_after"]:
            self._give_up(row, now, "Not sent before the trip started.")
            return
        try:
            self.send({"id": row["id"], "to": row["recipient"], "subject": row["subject"],
                       "body": row["body"], "kind": row["kind"],
                       "reply_to": json.loads(row["reply_to"])})
        except Exception as e:
            errors.record(self.data_dir, f"mail {row['id']} ({row['kind']}) not sent: "
                                         f"{type(e).__name__}")
            self._failed(row, now, f"{type(e).__name__}: {e}")
        else:
            with self.db.transaction() as conn:
                conn.execute("DELETE FROM mail WHERE id = ?", (row["id"],))

    def _failed(self, row, now, error):
        first = row["first_failed_at"] or clock.stamp(now)
        attempts = row["attempts"] + 1
        wait = RETRY_AFTER_MINUTES[min(attempts, len(RETRY_AFTER_MINUTES)) - 1]
        retrying = now - clock.parse(first) < RETRY_FOR
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE mail SET first_failed_at = ?, attempts = ?, last_error = ?,"
                " next_attempt = ?, retrying = ? WHERE id = ?",
                (first, attempts, error, clock.stamp(now + dt.timedelta(minutes=wait)),
                 retrying, row["id"]))

    def _give_up(self, row, now, reason):
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE mail SET retrying = 0, last_error = ?, first_failed_at = "
                "COALESCE(first_failed_at, ?) WHERE id = ?",
                (reason, clock.stamp(now), row["id"]))

    def failures(self, conn):
        rows = conn.execute("SELECT * FROM mail WHERE first_failed_at IS NOT NULL ORDER BY id")
        return [{"id": r["id"], "to": r["recipient"], "subject": r["subject"], "kind": r["kind"],
                 "first_failed_at": r["first_failed_at"], "attempts": r["attempts"],
                 "last_error": r["last_error"], "retrying": bool(r["retrying"])} for r in rows]

    def start(self):
        if not self.immediate:
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def stop(self):
        self._stopped = True
        self._wake.set()
        if self._thread:
            self._thread.join(5)

    def _run(self):
        while not self._stopped:
            self._wake.wait(0.5)
            self._wake.clear()
            if self._stopped:
                break
            try:
                self.flush()
            except Exception as e:
                errors.record(self.data_dir, "sending mail failed", e)

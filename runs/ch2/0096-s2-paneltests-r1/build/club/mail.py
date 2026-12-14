"""Getting queued mail out of the door, and retrying when that fails."""

import json
import logging
import os
import threading
import time

from .errors import StartupError

log = logging.getLogger("club")
RETRY_FOR = 24 * 3600


class OutboxSender:
    """Writes each email as a JSON file in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.folder = os.path.join(data_dir, "outbox")

    def send(self, message, number):
        """Deliver one email or raise. `number` is stable across retries and restarts."""
        os.makedirs(self.folder, exist_ok=True)
        path = os.path.join(self.folder, f"{number:010d}.json")
        with open(path + ".tmp", "w", encoding="utf-8") as handle:
            json.dump(message, handle, ensure_ascii=False, indent=2)
        os.replace(path + ".tmp", path)


# To use a real mail service, write a class with the same two methods, add it here
# and set MAIL_SENDER to its name.
SENDERS = {"outbox": OutboxSender}


def make_sender(name, data_dir):
    if name not in SENDERS:
        raise StartupError(f"MAIL_SENDER must be one of {', '.join(SENDERS)}, not {name!r}.")
    return SENDERS[name](data_dir)


class Mailer:
    """A background thread that sends what is in the mail table."""

    def __init__(self, db, clock, sender):
        self.db, self.clock, self.sender = db, clock, sender
        self.condition = threading.Condition()
        self.wanted = self.done = 0
        self.stopping = False
        self.retry_at = {}
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self.thread.start()

    def stop(self):
        with self.condition:
            self.stopping = True
            self.condition.notify_all()
        self.thread.join(timeout=5)

    def wake(self, wait=0):
        """Send now; wait up to `wait` seconds for that pass to finish."""
        with self.condition:
            self.wanted += 1
            target = self.wanted
            self.condition.notify_all()
            if wait:
                self.condition.wait_for(lambda: self.done >= target, timeout=wait)

    def _run(self):
        while True:
            with self.condition:
                self.condition.wait_for(lambda: self.stopping or self.wanted > self.done, 1)
                if self.stopping:
                    return
                target = self.wanted
            try:
                self.deliver()
            except Exception:
                log.exception("Sending mail went wrong")
            with self.condition:
                self.done = target
                self.condition.notify_all()

    def deliver(self):
        now = self.clock.now()
        with self.db.lock:
            rows = self.db.all("SELECT * FROM mail WHERE gave_up = 0 ORDER BY id")
        for row in rows:
            # Retry after a growing pause, or at once if the club clock has moved on.
            if (row["attempts"] and time.monotonic() < self.retry_at.get(row["id"], 0)
                    and now - row["tried_at"] < 60):
                continue
            with self.db.lock:
                if self._out_of_date(row, now):
                    self.db.run("DELETE FROM mail WHERE id = ?", row["id"])
                    continue
            self._send(row, now)

    def _out_of_date(self, row, now):
        if row["kind"] == "login":
            return not self.db.one("SELECT 1 FROM login_tokens WHERE token_hash = ?",
                                   row["token_hash"])
        if row["kind"] == "reminder":
            return not self.db.one(
                "SELECT 1 FROM trips t JOIN bookings b ON b.trip_id = t.id "
                "WHERE t.id = ? AND b.member_id = ? AND b.status = 'going' AND t.cancelled = 0 "
                "AND t.starts_at = ? AND t.starts_at > ?",
                row["trip_id"], row["member_id"], row["trip_starts_at"], now)
        return False

    def _send(self, row, now):
        message = {"to": row["address"], "subject": row["subject"], "body": row["body"],
                   "kind": row["kind"], "reply_to": json.loads(row["reply_to"])}
        try:
            self.sender.send(message, row["id"])
        except Exception as problem:
            attempts = row["attempts"] + 1
            self.retry_at[row["id"]] = time.monotonic() + min(60, 2 ** min(attempts, 6))
            gave_up = now - row["queued_at"] >= RETRY_FOR
            log.error("Could not send %s mail number %s: %s", row["kind"], row["id"], problem)
            with self.db.lock:
                self.db.run("UPDATE mail SET attempts = ?, tried_at = ?, error = ?, gave_up = ? "
                            "WHERE id = ?", attempts, now, str(problem), gave_up, row["id"])
        else:
            self.retry_at.pop(row["id"], None)
            with self.db.lock:
                self.db.run("DELETE FROM mail WHERE id = ?", row["id"])

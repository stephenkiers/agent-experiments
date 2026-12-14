"""Delivery of queued mail, with retries, away from the request that caused it."""
import json
import logging
import threading
import time

from .clock import iso

log = logging.getLogger("club")

# Seconds to wait after each failure; after the last one we give up.
RETRY_DELAYS = [60, 300, 900, 3600, 3 * 3600, 6 * 3600, 12 * 3600]


class Dispatcher:
    def __init__(self, database, clock, sender):
        self.database = database
        self.clock = clock
        self.sender = sender
        self._wake = threading.Event()

    def start(self):
        threading.Thread(target=self._loop, daemon=True).start()

    def wake(self, wait=1.0):
        """Send what is queued, waiting briefly so it has normally gone before we reply."""
        self._wake.set()
        deadline = time.monotonic() + wait
        while time.monotonic() < deadline:
            with self.database.transaction() as db:
                if not db.execute("SELECT 1 FROM mail WHERE status='pending'"
                                  " AND attempts=0").fetchone():
                    return
            time.sleep(0.005)

    def _loop(self):
        while True:
            self._wake.wait(0.5)
            self._wake.clear()
            try:
                self._send_due()
            except Exception:
                log.exception("mail delivery failed unexpectedly")

    def _send_due(self):
        with self.database.transaction() as db:
            ids = [row["id"] for row in db.execute(
                "SELECT id FROM mail WHERE status='pending' AND next_attempt<=? ORDER BY id",
                (self.clock.now(),))]
        for mail_id in ids:
            self._send(mail_id)

    def _send(self, mail_id):
        with self.database.transaction() as db:
            # Looked up again: it may have been cancelled since the list was made.
            row = db.execute("SELECT m.*, t.starts_at FROM mail m LEFT JOIN trips t"
                             " ON t.id=m.trip_id WHERE m.id=? AND m.status='pending'",
                             (mail_id,)).fetchone()
            if row is None:
                return
            if (row["attempts"] and row["kind"] in ("reminder", "place_free")
                    and row["starts_at"] <= self.clock.now()):
                db.execute("UPDATE mail SET status='failed' WHERE id=?", (mail_id,))
                return
        try:
            self.sender.send({
                "id": row["id"], "to": row["recipient"], "subject": row["subject"],
                "body": row["body"], "kind": row["kind"],
                "reply_to": json.loads(row["reply_to"])})
        except Exception as error:
            log.error("could not send mail %s to %s: %s", mail_id, row["recipient"], error)
            attempts = row["attempts"] + 1
            give_up = attempts > len(RETRY_DELAYS)
            delay = 0 if give_up else RETRY_DELAYS[attempts - 1]
            with self.database.transaction() as db:
                db.execute("UPDATE mail SET status=?, attempts=?, next_attempt=?, error=?"
                           " WHERE id=? AND status='pending'",
                           ("failed" if give_up else "pending", attempts,
                            self.clock.now() + delay, str(error)[:500], mail_id))
        else:
            with self.database.transaction() as db:
                db.execute("UPDATE mail SET status='sent' WHERE id=?", (mail_id,))


def failures(unit):
    """Mail that has failed and not since got through. Bodies hold login links, so omit them."""
    return [{"id": row["id"], "to": row["recipient"], "subject": row["subject"],
             "kind": row["kind"], "trip_id": row["trip_id"], "created_at": iso(row["created_at"]),
             "attempts": row["attempts"], "error": row["error"],
             "gave_up": row["status"] == "failed"}
            for row in unit.all("SELECT * FROM mail WHERE error<>''"
                                " AND status IN ('pending','failed') ORDER BY id DESC")]

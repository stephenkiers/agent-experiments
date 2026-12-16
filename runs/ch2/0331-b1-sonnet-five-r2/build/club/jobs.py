"""Things to do at a set time, such as sending a reminder.

Jobs are rows in the database, so they survive restarts, and anything that fell
due while the server was down runs as soon as it is back. A handler runs inside
the transaction that removes its job, so its database changes (including queued
mail) happen exactly once.
"""
import json
import logging
import threading
import time

from .clock import to_iso

log = logging.getLogger(__name__)

POLL_SECONDS = 0.25  # also picks up changes to now.txt
RETRY_FAILED_SECONDS = 60


def schedule(db, kind, key, due_at, payload=None):
    """Run the `kind` handler at `due_at`. Replaces any job with the same kind and key."""
    db.execute("INSERT OR REPLACE INTO jobs (kind, key, due_at, payload) VALUES (?, ?, ?, ?)",
               (kind, str(key), to_iso(due_at), json.dumps(payload or {})))


def cancel(db, kind, key):
    db.execute("DELETE FROM jobs WHERE kind = ? AND key = ?", (kind, str(key)))


class Runner:
    def __init__(self, store, clock):
        self._store = store
        self._clock = clock
        self._handlers = {}  # kind: handler(db, payload, now)
        self._failed = {}  # job id: monotonic time of the next try

    def register(self, kind, handler):
        self._handlers[kind] = handler

    def start(self):
        threading.Thread(target=self._loop, name="jobs", daemon=True).start()

    def _loop(self):
        while True:
            try:
                self.run_due()
            except Exception:
                log.exception("could not run due jobs")
            time.sleep(POLL_SECONDS)

    def run_due(self):
        now = self._clock.now()
        with self._store.transaction() as db:
            due = [row["id"] for row in db.execute(
                "SELECT id FROM jobs WHERE due_at <= ? ORDER BY due_at, id", (to_iso(now),))]
        for job_id in due:
            if self._failed.get(job_id, 0) > time.monotonic():
                continue
            try:
                self._run_one(job_id, now)
                self._failed.pop(job_id, None)
            except Exception:
                log.exception("job %s failed; it will be tried again", job_id)
                self._failed[job_id] = time.monotonic() + RETRY_FAILED_SECONDS

    def _run_one(self, job_id, now):
        with self._store.transaction() as db:
            job = db.execute("SELECT * FROM jobs WHERE id = ? AND due_at <= ?",
                             (job_id, to_iso(now))).fetchone()
            if job is None:  # cancelled or moved by an earlier job or a request
                return
            # Removed first, so a handler may schedule the same key again.
            db.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
            self._handlers[job["kind"]](db, json.loads(job["payload"]), now)

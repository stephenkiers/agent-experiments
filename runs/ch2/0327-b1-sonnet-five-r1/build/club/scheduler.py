"""Timed work, done with no request being made.

A job is a function `job(conn, now)` that looks in the database for anything due
at `now`, does it, and records that it did, all on `conn`. It is run about twice
a second. Because "what is due" comes from saved data, work that fell due while
the server was down happens at the next start, and moving a trip's time needs no
rescheduling.

Jobs must not send mail directly: use mailer.queue(conn, ...).
"""

import logging
import threading

log = logging.getLogger(__name__)

TICK_SECONDS = 0.25


class Ticker(threading.Thread):
    """Calls `work()` repeatedly in the background; errors are logged, not fatal."""

    def __init__(self, name, work):
        super().__init__(name=name, daemon=True)
        self._work = work
        self._stopping = threading.Event()

    def run(self):
        while not self._stopping.is_set():
            try:
                self._work()
            except Exception:
                log.exception("%s failed; will try again", self.name)
            self._stopping.wait(TICK_SECONDS)

    def stop(self):
        self._stopping.set()
        if self.is_alive():
            self.join(timeout=5)


class Scheduler:
    def __init__(self, db, clock):
        self._db = db
        self._clock = clock
        self._jobs = []

    def add(self, job):
        self._jobs.append(job)

    def run_due(self):
        """Run every job once, each in its own transaction."""
        for job in self._jobs:
            try:
                with self._db.transaction() as conn:
                    job(conn, self._clock.now())
            except Exception:
                log.exception("job %s failed; will try again", job.__name__)

"""The background thread that does the timed work."""
import logging
import threading
from datetime import timedelta

from . import trips

REMINDER_NOTICE = timedelta(hours=24)
# Timed work is due within 2 seconds of its time.
INTERVAL_SECONDS = 0.5


class Scheduler(threading.Thread):
    """Looks for due reminders, rather than setting timers.

    This copes with a restart, a changed trip and a clock that jumps.
    """

    def __init__(self, store, clock):
        super().__init__(name="scheduler", daemon=True)
        self._store = store
        self._clock = clock
        self._stopping = threading.Event()

    def run(self):
        while not self._stopping.is_set():
            try:
                with self._store.transaction() as db:
                    trips.send_due_reminders(db, self._clock.now(), REMINDER_NOTICE)
            except Exception:
                logging.exception("Could not send reminders; will try again")
            self._stopping.wait(INTERVAL_SECONDS)

    def stop(self):
        self._stopping.set()
        self.join(timeout=5)

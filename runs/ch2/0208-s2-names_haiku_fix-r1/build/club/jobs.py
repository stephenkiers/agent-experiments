"""The background worker: things that happen at a set time, and mail delivery.

Every second it expires offers that ran out, sends reminders that are due, and
sends or retries mail. Nothing waits for a request to be made.
"""

import logging
import threading

from . import trips

log = logging.getLogger("club")
INTERVAL_SECONDS = 1.0


def sweep(app):
    ctx = app.context()
    with app.store.transaction() as state:
        for trip in state["trips"].values():
            trips.expire_offers(ctx, state, trip)
            trips.remind(ctx, state, trip)
    app.mailer.deliver(app.store, app.clock)


class Worker(threading.Thread):
    def __init__(self, app, interval=INTERVAL_SECONDS):
        super().__init__(name="club-worker", daemon=True)
        self.app = app
        self.interval = interval
        self._stop_requested = threading.Event()

    def run(self):
        while True:
            try:
                sweep(self.app)
            except Exception:
                log.exception("The background sweep failed; it will try again shortly.")
            if self._stop_requested.wait(self.interval):
                return

    def stop(self):
        self._stop_requested.set()

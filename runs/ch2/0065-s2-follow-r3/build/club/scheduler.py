"""Does the timed work: reminders, empty-place alerts and late offers."""

import logging
import threading
import time

from . import bookings

INTERVAL_SECONDS = 0.25


def tick(app):
    for trip_id in app.run(bookings.upcoming_trip_ids):
        # One transaction per trip, so a fault in one does not hold up the others.
        try:
            app.run(lambda ctx: bookings.settle(ctx, trip_id))
        except Exception:
            logging.exception("Timed work failed for trip %s", trip_id)


def start(app):
    def loop():
        while True:
            try:
                tick(app)
            except Exception:
                logging.exception("Timed work failed")
            time.sleep(INTERVAL_SECONDS)

    threading.Thread(target=loop, daemon=True, name="scheduler").start()

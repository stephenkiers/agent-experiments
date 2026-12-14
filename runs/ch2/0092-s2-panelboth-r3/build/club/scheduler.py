"""Work done because the time has come rather than because someone asked."""
import logging
import threading
import time

from . import bookings

INTERVAL = 0.5  # seconds; timed work must happen within 2 seconds of its time


def tick(store, mailer):
    with store.transaction() as tx:
        ids = [row["id"] for row in tx.all(
            "SELECT id FROM trips WHERE cancelled = 0 AND starts_at > ?", tx.now)]
    for trip_id in ids:
        # A transaction each, so that trouble with one trip doesn't hold up the others.
        try:
            with store.transaction() as tx:
                trip = tx.one("SELECT * FROM trips WHERE id = ?", trip_id)
                if bookings.is_late(tx, trip):
                    bookings.settle(tx, trip_id)  # offers places still free as the window opens
                else:
                    bookings.send_due_reminders(tx, trip)
                bookings.check_empty_places(tx, trip)
        except Exception:
            logging.exception("timed work for trip %s failed; will try again", trip_id)
    mailer.wake()


def start(store, mailer):
    def run():
        while True:
            try:
                tick(store, mailer)
            except Exception:
                logging.exception("timed work failed; will try again")
            time.sleep(INTERVAL)

    threading.Thread(target=run, name="scheduler", daemon=True).start()

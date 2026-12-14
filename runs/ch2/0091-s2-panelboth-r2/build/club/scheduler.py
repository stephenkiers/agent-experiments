"""Work that happens because of the time: reminders, late offers and mail retries."""

import logging
import threading
import time

from . import bookings

INTERVAL = 0.25


def run_due_work(app):
    with app.database.transaction() as db:
        ids = [row["id"] for row in db.execute(
            "SELECT id FROM trips WHERE cancelled = 0 AND starts_at > ?", (app.now(),))]
    for trip_id in ids:
        try:
            with app.database.transaction() as db:
                bookings.settle(app, db, trip_id)
                bookings.send_due_reminders(app, db, bookings.get_trip(db, trip_id))
        except Exception:
            logging.exception("Timed work failed for trip %s", trip_id)


def _repeat(step, pause):
    while True:
        try:
            step()
        except Exception:
            logging.exception("Background work failed")
        pause()


def start(app):
    def queue_work():
        run_due_work(app)
        app.mailer.after_change()

    def send_mail():
        app.mailer.flush()

    def wait_for_mail():
        app.mailer.wake.wait(INTERVAL)
        app.mailer.wake.clear()

    jobs = [(queue_work, lambda: time.sleep(INTERVAL))]
    if not app.mailer.immediate:  # a slow mail service mustn't hold up reminders
        jobs.append((send_mail, wait_for_mail))
    for job in jobs:
        threading.Thread(target=_repeat, args=job, daemon=True).start()

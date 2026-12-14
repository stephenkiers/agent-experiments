"""Timed work: reminders, late offers, alerts and mail retries.

It looks at the clock several times a second rather than sleeping until a set time, because
the clock can be moved and because anything missed while stopped must go out on restart.
"""
import logging
import threading

from . import bookings

log = logging.getLogger("club.scheduler")

INTERVAL = 0.25


def tick(app):
    with app.transaction() as ctx:
        ids = [row["id"] for row in ctx.all(
            "SELECT id FROM trips WHERE NOT cancelled AND starts_at > ?", ctx.now)]
    for trip_id in ids:
        try:
            with app.transaction() as ctx:  # one each, so a bad trip can't stop the rest
                bookings.settle(ctx, trip_id)
        except Exception:
            log.exception("timed work failed for trip %s", trip_id)


def start(app):
    """Run the timer and the mail delivery on their own threads until the returned event is set."""
    stop = threading.Event()

    def every(job):
        while not stop.is_set():
            try:
                job()
            except Exception:
                log.exception("background job failed")
            stop.wait(INTERVAL)

    # Separate threads, so a slow mail service can't hold up the timer.
    for job in (lambda: tick(app), app.mailer.flush):
        threading.Thread(target=every, args=(job,), daemon=True).start()
    return stop

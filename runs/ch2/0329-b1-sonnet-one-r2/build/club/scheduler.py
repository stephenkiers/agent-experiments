"""Timed work: reminders and mail retries, without waiting for a request.

Two threads, so that a slow mail service can't hold up anything else.
"""
import logging
import threading

from . import bookings

INTERVAL = 0.5      # seconds; the clock may be moved by now.txt, so poll it


def _timed_work(app, stopping):
    while not stopping.is_set():
        try:
            with app.db.transaction():
                bookings.settle_all(app)
            app.mail.wake.set()
        except Exception:
            logging.exception("Timed work failed")
        stopping.wait(INTERVAL)


def _delivery(app, stopping):
    while not stopping.is_set():
        app.mail.wake.wait(INTERVAL)
        app.mail.wake.clear()
        if stopping.is_set():
            return
        try:
            app.mail.deliver_due()
        except Exception:
            logging.exception("Mail delivery failed")


def start(app):
    """Begin the timed work; returns a function that stops it."""
    stopping = threading.Event()
    threads = [threading.Thread(target=work, args=(app, stopping), daemon=True)
               for work in (_timed_work, _delivery)]
    for thread in threads:
        thread.start()

    def stop():
        stopping.set()
        app.mail.wake.set()
        for thread in threads:
            thread.join(timeout=5)
    return stop

"""Holds the database, settings and clock, and runs one operation at a time."""
import contextlib
import logging
import os
import threading

from . import config, db, mail, members, reminders
from .clock import Clock

TICK_SECONDS = 0.5


class Tx:
    """What an operation works with. `now` stays the same throughout."""

    def __init__(self, database, settings, now):
        self.db = database
        self.config = settings
        self.now = now

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)


class App:
    def __init__(self, data_dir, organiser_email):
        os.makedirs(data_dir, exist_ok=True)
        self.outbox_dir = os.path.join(data_dir, "outbox")
        os.makedirs(self.outbox_dir, exist_ok=True)
        self.config = config.load(data_dir)
        self.clock = Clock(data_dir)
        self.db = db.connect(os.path.join(data_dir, "club.db"))
        # One operation at a time, so two people can never take the same place.
        # Ample for a club of a few hundred.
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.timer = None
        with self.transaction() as tx:
            members.ensure_first_organiser(tx, organiser_email)

    @contextlib.contextmanager
    def transaction(self):
        """All of an operation happens, or none of it, mail included."""
        with self.lock:
            tx = Tx(self.db, self.config, self.clock.now())
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield tx
                # Anyone who has just become due a reminder gets it now.
                reminders.send_due(tx)
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            try:
                mail.deliver(tx, self.outbox_dir)
            except OSError:
                logging.exception("Could not write mail; will try again")

    def start_timer(self):
        self.timer = threading.Thread(target=self._tick, daemon=True)
        self.timer.start()

    def _tick(self):
        while not self.stopping.wait(TICK_SECONDS):
            try:
                with self.transaction():
                    pass  # every transaction sends due reminders and mail
            except Exception:
                logging.exception("Timed work failed; will try again")

    def close(self):
        self.stopping.set()
        if self.timer:
            self.timer.join()
        self.db.close()

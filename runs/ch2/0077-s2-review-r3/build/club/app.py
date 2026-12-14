"""The running service: its parts, the background work and its health."""
import logging
import threading
import time

from . import backups, reminders
from .clock import Clock
from .context import Context
from .db import Store
from .settings import Config

CHECK_EVERY = 0.5  # seconds; timed work must happen within 2
STALLED_AFTER = 15  # seconds without a successful check


class App:
    def __init__(self, data_dir):
        self.store = Store(data_dir)
        self.clock = Clock(data_dir)
        self.config = Config(data_dir)
        self.config.get()  # refuse to start on a broken config.json
        self._last_reminders = time.monotonic()
        self._backup_failing = False

    def context(self, db):
        return Context(db, self.clock.now(), self.config.get())

    def send_reminders(self):
        with self.store.transaction() as db:
            due = [trip["id"] for trip in reminders.due_trips(self.context(db))]
        failed = False
        for trip_id in due:
            # One transaction each, so that a fault in one does not hold up the rest.
            try:
                with self.store.transaction() as db:
                    ctx = self.context(db)
                    for trip in reminders.due_trips(ctx):
                        if trip["id"] == trip_id:
                            reminders.send_for(ctx, trip)
            except Exception:
                logging.exception("Reminders for trip %s failed; will try again", trip_id)
                failed = True
        if not failed:
            self._last_reminders = time.monotonic()

    def tick(self):
        try:
            self.send_reminders()
        except Exception:
            logging.exception("Sending reminders failed; will try again")
        try:
            backups.daily(self.store, self.clock.now(), self.config.get())
            self._backup_failing = False
        except Exception:
            if not self._backup_failing:
                logging.exception("Backup failed; will keep trying")
            self._backup_failing = True
        self.store.flush_mail()

    def start_background_work(self):
        def run():
            while True:
                try:
                    self.tick()
                except Exception:
                    logging.exception("Background work failed")
                time.sleep(CHECK_EVERY)

        threading.Thread(target=run, name="background", daemon=True).start()

    def problems(self):
        """What someone running the service needs to look at."""
        found = []
        if self.store.mail_failing:
            found.append("Emails are stuck: they cannot be written to the outbox")
        if time.monotonic() - self._last_reminders > STALLED_AFTER:
            found.append("Reminders are not running")
        if self._backup_failing:
            found.append("Backups are failing")
        self.config.get()  # so that a fresh mistake shows at once
        if self.config.problem:
            found.append(self.config.problem)
        return found

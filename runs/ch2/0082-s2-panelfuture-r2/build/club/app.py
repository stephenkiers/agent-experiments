"""Puts the service together and runs its timed work."""
import logging
import os
import threading

from . import bookings, mail, members, portability, settings, wording
from .clock import Clock
from .db import Database


class App:
    def __init__(self, data_dir, organiser_email, import_file=None):
        os.makedirs(data_dir, exist_ok=True)
        self.settings = settings.load(data_dir)
        self.clock = Clock(data_dir)
        self.wording = wording.Wording()
        self.sender = mail.make_sender(self.settings.mail_sender, data_dir)
        self.db = Database(data_dir)
        with self.db.transaction() as conn:
            if import_file:
                if portability.is_empty(conn):
                    portability.load(conn, import_file)
                    logging.warning("Loaded the club's records from %s", import_file)
                else:
                    logging.warning("IMPORT_FILE ignored: this server already has records")
            members.apply_organiser_email(self, conn, organiser_email)
        self.worker = Worker(self)


class Worker(threading.Thread):
    """Issues reminders and delivers mail, several times a second or when woken."""

    INTERVAL = 0.5

    def __init__(self, app):
        super().__init__(daemon=True)
        self.app = app
        self._state = threading.Condition()
        self._asked = self._done = 0

    def run(self):
        while True:
            with self._state:
                self._state.wait_for(lambda: self._asked > self._done, self.INTERVAL)
                asked = self._asked
            try:
                with self.app.db.transaction() as conn:
                    bookings.queue_reminders(self.app, conn)
                mail.deliver_due(self.app)
            except Exception:
                logging.exception("Timed work failed; will try again")
            with self._state:
                self._done = asked
                self._state.notify_all()

    def flush(self, timeout=1.0):
        """Ask for a pass now and wait a moment for it, so mail goes at once."""
        with self._state:
            self._asked += 1
            asked = self._asked
            self._state.notify_all()
            self._state.wait_for(lambda: self._done >= asked, timeout)

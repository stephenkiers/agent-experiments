"""Ties the pieces together and runs the clock."""
import os
import threading
import traceback
from contextlib import contextmanager

from . import bookings, errors, mail, times
from .context import Context
from .db import Database
from .settings import Settings
from .templates import Templates


class App:
    def __init__(self, data_dir, mail_sender=None):
        self.data_dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
        self.settings = Settings(data_dir)
        self.database = Database(data_dir)
        self.templates = Templates(data_dir)
        self.postman = mail.Postman(self.database, data_dir,
                                    mail.load_sender(mail_sender, data_dir))
        self._stopping = threading.Event()
        self._clock_thread = threading.Thread(target=self._clock, daemon=True)

    @contextmanager
    def work(self):
        """One all-or-nothing piece of work."""
        with self.database.transaction() as db:
            yield Context(db, times.now(self.data_dir), self.settings.current(), self.templates)

    def run_due(self):
        with self.work() as ctx:
            bookings.run_due(ctx)

    def start_background(self):
        self.postman.start()
        self._clock_thread.start()

    def stop_background(self):
        self._stopping.set()
        self.postman.stop()
        self._clock_thread.join()
        self.postman.join()

    def _clock(self):
        while not self._stopping.is_set():
            try:
                self.run_due()
            except Exception:
                errors.record(self.data_dir, "Timed work failed:\n" + traceback.format_exc())
            self._stopping.wait(0.5)

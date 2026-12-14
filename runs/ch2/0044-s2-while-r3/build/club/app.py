"""Holds the database and runs one piece of work at a time."""

import logging
import threading
from contextlib import contextmanager

from . import db, mail, members, reminders
from .settings import Settings

log = logging.getLogger("club")


class App:
    def __init__(self, data_dir, organiser_email):
        self.settings = Settings(data_dir)
        self.settings.data_dir.mkdir(parents=True, exist_ok=True)
        self.db = db.connect(self.settings.data_dir / "club.db")
        self.lock = threading.Lock()
        self.now = None     # set for the length of each piece of work
        self.config = None  # likewise
        if organiser_email:
            with self.db:
                members.create_first_organiser(self.db, organiser_email.strip())
        elif not self.db.execute("SELECT 1 FROM members").fetchone():
            log.warning("ORGANISER_EMAIL is not set, so nobody will be able to log in")

    @contextmanager
    def work(self):
        """One transaction. If it is refused or fails, nothing is changed."""
        with self.lock:
            self.now = self.settings.now()
            self.config = self.settings.config()
            with self.db:
                yield self
                reminders.send_due(self)
            try:
                mail.flush(self.db, self.settings.data_dir)
            except OSError:
                log.exception("could not write mail; it will be retried")

    def run_timed_work(self, stop, interval=0.25):
        while not stop.wait(interval):
            try:
                with self.work():
                    pass
            except Exception:
                log.exception("timed work failed")

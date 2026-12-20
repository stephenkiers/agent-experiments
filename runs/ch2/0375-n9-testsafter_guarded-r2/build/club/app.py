"""Puts the pieces together and runs the background work."""

import logging
import os
import threading
from pathlib import Path

from . import booking
from .clock import Clock
from .config import ConfigError, load
from .db import Database, one
from .mail import Mailer, ModuleSender, OutboxSender
from .members import clean_email
from .errors import Refused

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
log = logging.getLogger("club")


class App:
    def __init__(self, data_dir, organiser_email=None, mail_sender=None, templates=TEMPLATES):
        data_dir = Path(data_dir)
        data_dir.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(data_dir / "error.log", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        for old in list(log.handlers):
            log.removeHandler(old)
            old.close()
        log.addHandler(handler)
        self.settings = load(data_dir)
        self.clock = Clock(data_dir)
        sender = ModuleSender(mail_sender) if mail_sender else OutboxSender(data_dir)
        self.db = Database(data_dir / "club.db")
        self.mailer = Mailer(self.db, self.clock, self.settings, templates, sender)
        self._add_first_organiser(organiser_email)
        self._stop = threading.Event()
        self._threads = []

    @classmethod
    def from_environment(cls):
        data_dir = os.environ.get("DATA_DIR")
        if not data_dir:
            raise ConfigError("set DATA_DIR to the folder for the club's data")
        return cls(data_dir, os.environ.get("ORGANISER_EMAIL"), os.environ.get("MAIL_SENDER"))

    def _add_first_organiser(self, email):
        """Only for an empty database, so that a later removal sticks."""
        with self.db.transaction() as conn:
            if one(conn, "SELECT 1 FROM members LIMIT 1"):
                return
            try:
                address, key = clean_email(email)
            except Refused:
                raise ConfigError("set ORGANISER_EMAIL to the first organiser's email") from None
            conn.execute("INSERT INTO members (email, email_key, name, organiser)"
                         " VALUES (?, ?, 'Organiser', 1)", (address, key))

    def run(self, operation):
        """Run operation(conn, now) as one change, with timed work up to date."""
        with self.db.transaction() as conn:
            booking.tick(self, conn, self.clock.now())
        with self.db.transaction() as conn:
            now = self.clock.now()
            result = operation(conn, now)
            booking.tick(self, conn, now)
        self.mailer.dispatch()
        return result

    def tick(self):
        with self.db.transaction() as conn:
            booking.tick(self, conn, self.clock.now())

    def start_background(self):
        # Separate threads, so a slow mail service cannot delay the timed work.
        def timer():
            while not self._stop.wait(0.25):
                try:
                    self.tick()
                except Exception:
                    log.exception("Timed work failed")

        def poster():
            while not self._stop.is_set():
                self.mailer.wake.wait(0.25)
                self.mailer.wake.clear()
                try:
                    self.mailer.deliver_due()
                except Exception:
                    log.exception("Sending mail failed")

        self._threads = [threading.Thread(target=work, daemon=True) for work in (timer, poster)]
        for thread in self._threads:
            thread.start()

    def stop_background(self):
        self._stop.set()
        for thread in self._threads:
            thread.join(timeout=5)

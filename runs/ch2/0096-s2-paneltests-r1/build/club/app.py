"""Puts the parts together and runs each piece of work in its own transaction."""

import logging
import os
import threading

from . import accounts, config, timed
from .clock import Clock
from .context import Context
from .db import Database
from .errors import Refused, StartupError
from .fields import email
from .mail import Mailer, make_sender

log = logging.getLogger("club")
TICK_SECONDS = 0.25


class App:
    def __init__(self, data_dir, organiser_email, mail_sender):
        try:
            os.makedirs(data_dir, exist_ok=True)
        except OSError as problem:
            raise StartupError(f"DATA_DIR cannot be used: {problem}") from None
        self.config = config.load(data_dir)
        sender = make_sender(mail_sender, data_dir)
        self.db = Database(data_dir)
        self.clock = Clock(data_dir)
        self.mailer = Mailer(self.db, self.clock, sender)
        self._first_start(organiser_email)
        self.stopping = threading.Event()
        self.ticker = threading.Thread(target=self._tick_forever, daemon=True)

    def _first_start(self, organiser_email):
        with self.db.transaction():
            if self.db.one("SELECT 1 FROM meta WHERE key = 'set_up'"):
                return
            try:
                address = email(organiser_email)
            except Refused:
                raise StartupError("Set ORGANISER_EMAIL to the first organiser's email "
                                   "address.") from None
            accounts.create_first_organiser(self.context(), address)
            self.db.run("INSERT INTO meta VALUES ('set_up', '1')")

    def context(self, actor=None):
        return Context(self.db, self.config, self.clock.now(), actor)

    def start(self):
        self.mailer.start()
        self.ticker.start()

    def stop(self):
        self.stopping.set()
        self.ticker.join(timeout=5)
        self.mailer.stop()
        self.db.close()

    def tick(self):
        with self.db.transaction():
            timed.run(self.context())

    def _tick_forever(self):
        while not self.stopping.is_set():
            try:
                self.tick()
                self.mailer.wake()
            except Exception:
                log.exception("Timed work went wrong")
            self.stopping.wait(TICK_SECONDS)

    def perform(self, work):
        """Run `work()` (a request) with timed work brought up to date before and after."""
        with self.db.lock:
            self.tick()
            with self.db.transaction():
                result = work()
            self.tick()
        self.mailer.wake(wait=1)
        return result

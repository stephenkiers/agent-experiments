"""Ties storage, clock, settings and mail together."""
import logging
import threading
from contextlib import contextmanager
from pathlib import Path

from . import config, mail, members, waiting
from .context import Context
from .db import Database
from .templates import Templates
from .timeutil import Clock

TICK_SECONDS = 0.25
log = logging.getLogger(__name__)


class App:
    def __init__(self, data_dir, organiser_email, mail_sender="outbox"):
        data_dir = Path(data_dir)
        data_dir.mkdir(parents=True, exist_ok=True)
        self.config = config.load(data_dir)
        self.clock = Clock(data_dir)
        self.templates = Templates()
        self.db = Database(data_dir)
        self.mailer = mail.Mailer(self, mail.load_sender(mail_sender, data_dir))
        self._stop = threading.Event()
        with self.context() as ctx:
            members.ensure_first_organiser(ctx, organiser_email)

    @contextmanager
    def context(self):
        with self.db.transaction() as conn:
            yield Context(conn, self.clock.now(), self.config, self.templates)

    def perform(self, operation):
        """Run one request: catch up, act, follow through, then send the mail."""
        try:
            self.catch_up()
            with self.context() as ctx:
                result = operation(ctx)
                waiting.run_due(ctx)
            return result
        finally:
            self.mailer.flush(retries=False)

    def catch_up(self):
        with self.context() as ctx:
            waiting.run_due(ctx)

    def tick(self):
        self.catch_up()
        self.mailer.flush()

    def run_timer(self):
        """Do timed work (reminders, lapsed offers, retries) until stopped."""
        while not self._stop.wait(TICK_SECONDS):
            try:
                self.tick()
            except Exception:
                log.exception("Timed work failed; trying again shortly")

    def stop(self):
        self._stop.set()

"""Holds the parts of the running service together."""

import logging
import threading
import time

from . import accounts, schedule
from .clock import Clock
from .db import open_database
from .mail import MailCommand, Outbox

TICK_SECONDS = 0.25


def read_categories(path):
    """One per line, read at start-up. 'other' is always allowed."""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    categories = [line.strip() for line in lines if line.strip()]
    if "other" not in (category.casefold() for category in categories):
        categories.append("other")
    return categories


class App:
    def __init__(self, data_dir, categories_file, first_treasurer, mail_command, login_url):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.categories = read_categories(categories_file)
        self.login_url = login_url
        self.clock = Clock(data_dir)
        self.db = open_database(data_dir / "claims.db")
        self.lock = threading.RLock()  # held for any use of the database
        self.outbox = None if mail_command else Outbox(data_dir)
        self.mail_command = MailCommand(mail_command) if mail_command else None
        with self.db:
            accounts.create_first_treasurer(self.db, first_treasurer)

    def run_due_work(self):
        with self.lock, self.db:
            schedule.run_due(self.db, self.clock.now())

    def flush_outbox(self):
        """File mail is written at once, so it is there when the reply arrives."""
        if self.outbox:
            with self.lock:
                self.outbox.flush(self.db)

    def start_background_work(self):
        self._repeat(lambda: (self.run_due_work(), self.flush_outbox()))
        if self.mail_command:
            # Its own thread, so a slow mail command delays nothing else.
            self._repeat(lambda: self.mail_command.send_due(self.db, self.lock))

    @staticmethod
    def _repeat(job):
        def loop():
            while True:
                try:
                    job()
                except Exception:
                    logging.exception("Background work failed; will try again")
                time.sleep(TICK_SECONDS)

        threading.Thread(target=loop, daemon=True).start()

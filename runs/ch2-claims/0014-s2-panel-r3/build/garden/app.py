"""Puts the parts together: storage, clock, mail and the timed work."""
import logging
import threading
import time

from . import members, timed
from .clock import Clock
from .db import Database
from .mail import Mailer

TICK_SECONDS = 0.25  # timed work must happen within 2 seconds


def read_categories(path):
    """One category per line. 'other' is always allowed."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        logging.warning("%s is missing; the only category is 'other'", path)
        lines = []
    categories = list(dict.fromkeys(line.strip() for line in lines if line.strip()))
    return categories if "other" in categories else categories + ["other"]


class App:
    def __init__(self, data_dir, categories, treasurer_email, mail_command=None):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.categories = categories
        self.clock = Clock(data_dir)
        self.db = Database(data_dir / "claims.sqlite3")
        with self.db.transaction() as conn:
            members.create_first_treasurer(conn, treasurer_email)
        self.mailer = Mailer(self.db, data_dir, mail_command)

    def run_timed_work(self):
        try:
            with self.db.transaction() as conn:
                timed.run_due(conn, self.clock.now())
        except Exception:
            logging.exception("timed work failed; will retry")
        self.mailer.flush()

    def start_ticking(self):
        def tick():
            while True:
                self.run_timed_work()
                time.sleep(TICK_SECONDS)

        threading.Thread(target=tick, daemon=True).start()

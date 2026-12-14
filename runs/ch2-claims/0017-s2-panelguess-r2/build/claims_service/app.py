"""Ties the database, clock, mail and timed work together."""

import threading
import time
import traceback
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime

from . import db, members, schedule
from .clock import Clock, uk_date
from .mail import Mailer

TICK_SECONDS = 0.25


@dataclass
class Context:
    """What one unit of work needs. All of it happens in one transaction."""

    db: object
    now: datetime
    today: date  # in the UK
    categories: list


class App:
    def __init__(self, data_dir, categories_file, mail_command=None):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.db = db.connect(data_dir / "claims.db")
        self.clock = Clock(data_dir)
        self.categories = load_categories(categories_file)
        self.lock = threading.RLock()
        self.mailer = Mailer(self, data_dir / "outbox", mail_command)

    @contextmanager
    def transaction(self):
        with self.lock, db.transaction(self.db):
            now = self.clock.now()
            yield Context(self.db, now, uk_date(now), self.categories)

    def run(self, work):
        """Run ``work(ctx)`` for a request, after any timed work that is already due."""
        with self.lock:
            self.run_due()
            try:
                with self.transaction() as ctx:
                    return work(ctx)
            finally:
                self.mailer.after_commit()

    def run_due(self):
        with self.transaction() as ctx:
            schedule.run_due(ctx)

    def ensure_first_treasurer(self, email):
        """Create the first treasurer on a brand new database only."""
        with self.transaction() as ctx:
            return members.ensure_first_treasurer(ctx, email)

    def start_background_work(self):
        threading.Thread(target=self._tick, daemon=True).start()
        self.mailer.start()

    def _tick(self):
        while True:
            try:
                with self.lock:
                    self.run_due()
                    self.mailer.after_commit()
            except Exception:
                traceback.print_exc()
            time.sleep(TICK_SECONDS)


def load_categories(path):
    """One category per line. "other" is always accepted."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        print(f"Warning: {path} not found; only 'other' will be accepted.")
        lines = []
    categories = {}
    for name in (line.strip() for line in lines):
        if name:
            categories.setdefault(name.casefold(), name)
    categories.setdefault("other", "other")
    return list(categories.values())

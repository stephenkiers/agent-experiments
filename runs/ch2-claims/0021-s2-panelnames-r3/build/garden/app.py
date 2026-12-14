"""Puts the pieces together and runs the background work."""

import logging
import threading
from contextlib import contextmanager
from pathlib import Path

from . import members, scheduled
from .clock import Clock
from .db import Database
from .mail import Mailer
from .settings import Settings, load_categories

log = logging.getLogger(__name__)

TICK = 0.5  # seconds between looks at the clock


class App:
    def __init__(self, data_dir, categories_file, treasurer_email=None,
                 site_url="https://garden.example", mail_command=None):
        data_dir = Path(data_dir)
        data_dir.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.clock = Clock(data_dir / "now.txt")
        self.db = Database(data_dir / "claims.sqlite3")
        self.mailer = Mailer(self.db, self.clock, data_dir, mail_command)
        self.settings = Settings(data_dir / "settings.json")
        self.categories = load_categories(Path(categories_file))
        self.site_url = site_url.rstrip("/")

        with self.db.transaction():
            if not self.db.one("SELECT 1 FROM members LIMIT 1"):
                if not (treasurer_email or "").strip():
                    raise SystemExit("Set TREASURER_EMAIL for the first start.")
                members.create_first_treasurer(self.db, treasurer_email)

    @contextmanager
    def transaction(self):
        """Exclusive access to the data. Mail queued inside goes out after commit."""
        with self.lock:
            try:
                with self.db.transaction():
                    yield
            finally:
                self.mailer.write_outbox()

    def run_due_work(self):
        with self.transaction():
            scheduled.run_due(self)

    def start_background_work(self):
        self._start(self.run_due_work)
        # A slow mail command gets its own thread so it cannot delay anything else.
        if self.mailer.command:
            self._start(lambda: self.mailer.send_with_command(self.lock))

    def _start(self, job):
        stop = threading.Event()

        def loop():
            while True:
                try:
                    job()
                except Exception:
                    log.exception("Background work failed; will try again")
                stop.wait(TICK)

        threading.Thread(target=loop, daemon=True).start()

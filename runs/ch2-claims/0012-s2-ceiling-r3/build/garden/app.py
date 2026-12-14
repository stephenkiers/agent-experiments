"""Puts the parts together and runs the background work."""

import logging
import threading
import time

from . import categories, jobs, members
from .claim_store import ClaimFiles
from .clock import Clock
from .db import Database
from .mailer import Mailer

log = logging.getLogger(__name__)


class App:
    def __init__(self, data_dir, categories_file, treasurer_email, mail_command=None):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.clock = Clock(data_dir / "now.txt")
        self.db = Database(data_dir / "garden.db")
        self.mailer = Mailer(self.db, self.clock, data_dir / "outbox", mail_command)
        self.claim_files = ClaimFiles(data_dir / "claims")
        self.categories = categories.load(categories_file)
        with self.db.transaction():
            members.create_first_treasurer(self.db, treasurer_email)
            jobs.start(self)
            self.claim_files.write_all(self.db)

    def run_due_jobs(self):
        with self.db.transaction():
            jobs.run_due(self)

    def start_background_work(self):
        self.mailer.start()
        threading.Thread(target=self._tick, name="jobs", daemon=True).start()

    def _tick(self):
        while True:
            try:
                self.run_due_jobs()
            except Exception:
                log.exception("Timed work failed; will try again")
            time.sleep(0.25)

"""The parts of the service wired together, and its timed work."""

import logging
import threading

from . import accounts, config, files, trips
from .backup import Backups
from .clock import Clock
from .database import Database
from .mail import Outbox
from .messages import Messages

log = logging.getLogger(__name__)

TICK_SECONDS = 0.25


class App:
    def __init__(self, data_dir, organiser_email=None):
        files.make_private(data_dir)
        self.config = config.load(data_dir)
        files.make_private(self.config.backup_dir)
        self.clock = Clock(data_dir / "now.txt")
        self.messages = Messages(self.config)
        self.database = Database(data_dir / "club.sqlite3")
        self.outbox = Outbox(self.database, data_dir)
        self.backups = Backups(
            self.database, self.config.backup_dir,
            self.config.backup_hours, self.config.backup_keep,
        )
        if organiser_email:
            with self.database.transaction() as db:
                accounts.ensure_first_organiser(db, organiser_email)

    def flush_mail(self):
        try:
            self.outbox.flush()
        except OSError:
            # The change is saved and the mail is still queued; tick() retries.
            log.exception("could not write to the outbox")

    def tick(self):
        with self.database.transaction() as db:
            trips.send_due_reminders(self, db)
        self.flush_mail()
        self.backups.run_if_due(self.clock.now())

    def run_timed_work(self):
        """Call tick() repeatedly, on a background thread."""

        def loop():
            waiting = threading.Event()
            while True:
                try:
                    self.tick()
                except Exception:
                    log.exception("timed work failed; will try again")
                waiting.wait(TICK_SECONDS)

        threading.Thread(target=loop, name="timed-work", daemon=True).start()

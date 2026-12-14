"""Holds everything the service needs, and runs each piece of work as one transaction."""
import logging
import os
import threading
from contextlib import contextmanager

from . import claims, db, members
from .clock import Clock, stamp
from .files import write_json
from .mail import Mailer

log = logging.getLogger("garden")


class Work:
    """One unit of work: the database, one reading of the clock, and what it touched."""

    def __init__(self, app):
        self.db = app.db
        self.categories = app.categories
        self.now = app.clock.now()
        self.stamp = stamp(self.now)
        self.changed_claims = set()

    def send(self, recipient, subject, body, kind):
        """Queue an email. It goes out only if the rest of the work is saved."""
        self.db.execute(
            "INSERT INTO mail (recipient, subject, body, kind, next_attempt) VALUES (?, ?, ?, ?, ?)",
            (recipient, subject, body, kind, self.stamp))


class App:
    def __init__(self, data_dir, categories, mail_command=None, treasurer_email=None):
        self.data_dir = data_dir
        self.claims_dir = os.path.join(data_dir, "claims")
        os.makedirs(self.claims_dir, exist_ok=True)
        self.categories = categories
        self.clock = Clock(data_dir)
        self.lock = threading.RLock()
        self.db = db.connect(os.path.join(data_dir, "garden.db"))
        self.mailer = Mailer(self, mail_command)
        with self.work() as work:
            members.create_first_treasurer(work, treasurer_email)
            # Puts right any claim file that a crash or full disk left behind.
            work.changed_claims.update(claims.all_ids(work))

    @contextmanager
    def work(self):
        """All or nothing: claim files and emails follow only once the database has saved."""
        with self.lock:
            work = Work(self)
            with self.db:
                yield work
            self._write_claim_files(work)
            self.mailer.deliver()

    def _write_claim_files(self, work):
        for claim_id in sorted(work.changed_claims):
            try:
                write_json(os.path.join(self.claims_dir, f"{claim_id}.json"),
                           claims.view(work, claims.find(work, claim_id)), self.data_dir)
            except OSError:
                log.exception("Could not write the file for claim %s", claim_id)

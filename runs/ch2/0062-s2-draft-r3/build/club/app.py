"""Ties storage, clock and settings together. All work happens in a transaction."""
import os
import threading
from contextlib import contextmanager
from dataclasses import dataclass

from . import clock, config, db, mail, members, scheduled


class StartupError(Exception):
    pass


@dataclass
class Context:
    """What one transaction needs. `now` is fixed for the whole of it."""

    db: object
    config: config.Config
    now: int
    fallback_contact: str


class App:
    def __init__(self, data_dir, organiser_email):
        try:
            os.makedirs(os.path.join(data_dir, "outbox"), exist_ok=True)
            self.config = config.load(data_dir)
        except (OSError, config.ConfigError) as error:
            raise StartupError(str(error))
        self.outbox = os.path.join(data_dir, "outbox")
        self.clock = clock.Clock(data_dir)
        self.db = db.connect(data_dir)
        self.lock = threading.Lock()
        self.fallback_contact = ""
        self._first_start(organiser_email)

    def _first_start(self, organiser_email):
        with self.transaction() as ctx:
            row = ctx.db.execute("SELECT value FROM meta WHERE key = 'first_organiser'").fetchone()
            if row is None:
                email = members.normalise_email(organiser_email)
                if not email:
                    raise StartupError("set ORGANISER_EMAIL to the first organiser's address.")
                members.create_first_organiser(ctx, email)
                ctx.db.execute("INSERT INTO meta VALUES ('first_organiser', ?)", (email,))
            else:
                email = row["value"]
        self.fallback_contact = email

    @contextmanager
    def transaction(self):
        """Commit on success, roll back on any error, then deliver queued mail."""
        with self.lock:
            ctx = Context(self.db, self.config, self.clock.now(), self.fallback_contact)
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield ctx
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            try:
                mail.deliver(self.db, self.outbox)
            except OSError as error:
                # The change is saved; the mail stays queued for the next attempt.
                print(f"Could not write mail, will retry: {error}", flush=True)

    def run_due_work(self):
        with self.transaction() as ctx:
            scheduled.run(ctx)

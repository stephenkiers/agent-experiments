"""Puts the pieces together and runs the timed work."""

import logging
import os
import threading
from contextlib import contextmanager
from dataclasses import dataclass

from . import bookings, members, validate
from .clock import Clock
from .config import Settings, SettingsFile
from .db import Database
from .errors import Refused, StartupError
from .mail import Postman, Wording, load_sender

log = logging.getLogger("club")

TICK_SECONDS = 0.5


@dataclass
class Tx:
    """What one unit of work needs: the database, one reading of the clock, the settings."""

    db: object
    now: int
    settings: Settings
    wording: Wording

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def record(self, actor_id, action, *, member_id=None, trip_id=None):
        """Add to the history that organisers read at GET /log."""
        self.run(
            "INSERT INTO log (at, actor_id, action, member_id, trip_id) VALUES (?, ?, ?, ?, ?)",
            self.now, actor_id, action, member_id, trip_id,
        )


class Club:
    def __init__(self, data_dir, sender=None):
        os.makedirs(data_dir, exist_ok=True)
        handler = logging.FileHandler(os.path.join(data_dir, "errors.log"), encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(handler)

        self.settings_file = SettingsFile(data_dir)
        self.settings_file.load_at_startup()
        self.clock = Clock(data_dir)
        self.database = Database(data_dir)
        self.wording = Wording()
        self.postman = Postman(self, load_sender(sender, data_dir), wait_for_delivery=not sender)

    @classmethod
    def open(cls, data_dir, sender=None):
        try:
            return cls(data_dir, sender)
        except OSError as problem:
            raise StartupError(f"cannot use the data folder {data_dir}: {problem}") from None

    @contextmanager
    def transaction(self):
        with self.database.transaction() as db:
            yield Tx(db, self.clock.now(), self.settings_file.current(), self.wording)

    def ensure_first_organiser(self, address):
        """Done once only, so a first organiser who is later removed stays removed."""
        with self.transaction() as tx:
            if tx.one("SELECT 1 FROM meta WHERE key = 'first_organiser'"):
                return
            if not address:
                raise StartupError("set ORGANISER_EMAIL to the first organiser's email address.")
            try:
                members.make_first_organiser(tx, validate.email(address))
            except Refused:
                raise StartupError("ORGANISER_EMAIL is not a valid email address.") from None
            tx.run("INSERT INTO meta (key, value) VALUES ('first_organiser', 'done')")

    def tick(self):
        """Everything that happens because time has passed: offers lapsing, the late
        window opening, reminders falling due, old sign-ins expiring."""
        with self.transaction() as tx:
            upcoming = [row["id"] for row in tx.all(
                "SELECT id FROM trips WHERE cancelled = 0 AND starts_at > ?", tx.now)]
            for table in ("sessions", "login_tokens"):
                tx.run(f"DELETE FROM {table} WHERE expires_at <= ?", tx.now)
            tx.run("DELETE FROM login_requests WHERE at <= ?", tx.now - 3600)
        for trip_id in upcoming:  # one at a time, so a fault in one doesn't hold up the rest
            try:
                with self.transaction() as tx:
                    bookings.settle(tx, trip_id)
            except Exception:
                log.exception("Timed work failed for trip %s", trip_id)

    def start_background_work(self):
        def keep_time():
            pause = threading.Event()
            while True:
                try:
                    self.tick()
                    self.postman.wake()
                except Exception:
                    log.exception("Timed work failed")
                pause.wait(TICK_SECONDS)

        self.postman.start()
        threading.Thread(target=keep_time, name="timer", daemon=True).start()

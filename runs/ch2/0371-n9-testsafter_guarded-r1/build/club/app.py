"""Ties the pieces together and runs the timed work."""
import logging
from contextlib import contextmanager
from pathlib import Path

from . import booking
from .common import Clock, format_time, log
from .config import ConfigFile
from .db import Database
from .mail import Mailer

TICK_SECONDS = 0.5


class Work:
    """What one transaction needs: the database, the time, the settings, who's asking."""

    def __init__(self, conn, now, config):
        self.conn = conn
        self.now = now
        self.config = config
        self.actor = None

    def record(self, action, member_id=None, trip_id=None):
        """Add a line to the history that organisers read at GET /log."""
        self.conn.execute(
            "INSERT INTO history (at, actor_id, action, member_id, trip_id) VALUES (?,?,?,?,?)",
            (format_time(self.now), self.actor["id"] if self.actor else None, action,
             member_id, trip_id))


def history(work):
    rows = work.conn.execute(
        "SELECT h.*, a.email AS by_email, a.erased AS by_erased, m.email AS member_email, "
        "m.erased AS member_erased FROM history h "
        "LEFT JOIN members a ON a.id = h.actor_id "
        "LEFT JOIN members m ON m.id = h.member_id ORDER BY h.id")
    return [{"at": r["at"],
             "by": "Former member" if r["by_erased"] else r["by_email"],
             "action": r["action"],
             "member": "Former member" if r["member_erased"] else r["member_email"],
             "trip_id": r["trip_id"]} for r in rows]


class App:
    def __init__(self, data_dir, mail_module=None):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        _log_to(self.data_dir / "errors.log")
        self.config_file = ConfigFile(self.data_dir)
        self.config_file.load_strict()
        self.config_file.write_defaults_if_missing()
        self.clock = Clock(self.data_dir)
        self.db = Database(self.data_dir)
        self.mailer = Mailer(self.db, self.clock, self.data_dir, mail_module)

    @contextmanager
    def work(self):
        with self.db.transaction() as conn:
            yield Work(conn, self.clock.now(), self.config_file.load())

    def tick(self):
        """Move waiting lists, expire offers and send reminders that are due."""
        with self.db.lock:
            with self.work() as work:
                trip_ids = [r["id"] for r in work.conn.execute(
                    "SELECT id FROM trips WHERE starts_at > ? AND NOT cancelled ORDER BY "
                    "starts_at, id", (format_time(work.now),))]
            for trip_id in trip_ids:
                # One transaction each, so a fault in one trip doesn't stall the rest.
                try:
                    with self.work() as work:
                        booking.allocate(work, trip_id)
                except Exception:
                    log.exception("timed work failed for trip %s", trip_id)

    def run_timer(self, stop):
        while not stop.is_set():
            try:
                self.tick()
                if not self.mailer.send:
                    self.mailer.flush()
            except Exception:
                log.exception("timed work failed")
            stop.wait(TICK_SECONDS)


def _log_to(path):
    for old in log.handlers[:]:
        log.removeHandler(old)
        old.close()
    for handler in (logging.FileHandler(path, encoding="utf-8"), logging.StreamHandler()):
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(handler)

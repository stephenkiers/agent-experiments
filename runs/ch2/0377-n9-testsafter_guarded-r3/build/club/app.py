"""Ties the pieces together and runs the timed work."""
import logging
import os
import threading
from contextlib import contextmanager
from pathlib import Path

from . import bookings, clock, db, members
from .config import load_config
from .mail import Mailer

log = logging.getLogger("club")

TICK_SECONDS = 0.5


class App:
    def __init__(self, data_dir, organiser_email=None, mail_sender=None):
        data_dir = Path(data_dir).resolve()
        data_dir.mkdir(parents=True, exist_ok=True)
        os.environ["DATA_DIR"] = str(data_dir)  # for the mail sender
        self.log_handler = logging.FileHandler(data_dir / "server.log", encoding="utf-8")
        self.log_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(self.log_handler)
        self.config = load_config(data_dir)
        self.clock = clock.Clock(data_dir)
        self.lock = threading.RLock()
        self.db = db.connect(data_dir / "club.db")
        self.mailer = Mailer(self, mail_sender)
        self.stopping = threading.Event()
        self.ticker = None
        with self.lock, self.db:
            members.create_first_organiser(self, organiser_email)

    def now_text(self):
        return clock.to_text(self.clock.now())

    @contextmanager
    def transaction(self):
        """One change: all of it happens or none, then its mail is sent."""
        self.mailer.start_request()
        with self.lock, self.db:
            yield
        self.mailer.finish_request()

    def tick(self):
        """Timed work: reminders, and offers or moves that the clock has made due."""
        with self.lock, self.db:
            bookings.run_timed_work(self)

    def start_background_work(self):
        self.mailer.start()
        self.ticker = threading.Thread(target=self._run_ticks, daemon=True)
        self.ticker.start()

    def _run_ticks(self):
        while not self.stopping.is_set():
            try:
                self.tick()
                self.mailer.wake.set()
            except Exception:
                log.exception("Timed work failed")
            self.stopping.wait(TICK_SECONDS)

    def close(self):
        self.stopping.set()
        if self.ticker:
            self.ticker.join(timeout=5)
        self.mailer.stop()
        with self.lock:
            self.db.close()
        log.removeHandler(self.log_handler)
        self.log_handler.close()

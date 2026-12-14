"""The service's parts wired together, and the background timed work."""
import logging
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from . import members, senders, trips
from .clock import Clock
from .config import Config
from .db import Database
from .mail import Dispatcher
from .templates import Templates
from .unit import Unit

log = logging.getLogger("club")
ROOT = Path(__file__).resolve().parent.parent


class App:
    def __init__(self, data_dir, mail_sender="outbox"):
        data_dir = Path(data_dir)
        if not data_dir.exists():  # private: it holds phone numbers and login links
            data_dir.mkdir(parents=True, mode=0o700)
        (data_dir / "outbox").mkdir(exist_ok=True)
        self.clock = Clock(data_dir)
        self.config = Config(data_dir)
        self.database = Database(data_dir / "club.db")
        self.templates = Templates(ROOT / "templates")
        self.mail = Dispatcher(self.database, self.clock, senders.load(mail_sender, data_dir))

    @contextmanager
    def unit(self):
        with self.database.transaction() as db:
            yield Unit(db, self.config.current(), self.clock.now(), self.templates)

    def start(self, organiser_email):
        with self.unit() as unit:
            members.ensure_first_organiser(unit, organiser_email)
        self.mail.start()
        threading.Thread(target=self._timer, daemon=True).start()

    def _timer(self):
        """Reminders and the like, within a second of falling due (or after a restart)."""
        while True:
            try:
                with self.unit() as unit:
                    trips.settle_all(unit)
                self.mail.wake(wait=0)
            except Exception:
                log.exception("timed work failed")
            time.sleep(0.5)

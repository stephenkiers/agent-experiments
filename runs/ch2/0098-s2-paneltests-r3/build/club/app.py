"""Puts the parts together and runs the timer."""
import logging
import os
import threading
from contextlib import contextmanager
from logging.handlers import RotatingFileHandler

from . import config, db, members, places
from .clock import Clock
from .context import TEMPLATE_NAMES, Context, template
from .errors import Invalid
from .mail import SENDERS, Mailer

log = logging.getLogger("club")
TICK_SECONDS = 0.3


class App:
    def __init__(self, data_dir, environ):
        os.makedirs(data_dir, exist_ok=True)
        self.config = config.load(data_dir, environ, SENDERS)
        for name in TEMPLATE_NAMES:
            try:
                ok = template(name).startswith("Subject:") or name.startswith("partials/")
            except (OSError, UnicodeError):
                ok = False
            if not ok:
                raise config.ConfigError(
                    "templates/%s.txt is missing, unreadable or has no Subject: line" % name)
        handler = RotatingFileHandler(
            os.path.join(data_dir, "error.log"), maxBytes=1_000_000, backupCount=3, delay=True)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        for old in log.handlers:
            old.close()
        log.handlers = [handler]
        self.clock = Clock(data_dir)
        self.db = db.connect(data_dir)
        self.lock = threading.RLock()
        self.mailer = Mailer(self, SENDERS[self.config["mail_sender"]](data_dir, self.config))
        self._stopping = threading.Event()
        self._timer = None
        with self.work() as ctx:
            try:
                members.create_first_organiser(ctx, environ.get("ORGANISER_EMAIL"))
            except Invalid:
                raise config.ConfigError(
                    "ORGANISER_EMAIL must be the first organiser's email address")

    @contextmanager
    def work(self):
        """One transaction, saved if it finishes and undone if it raises."""
        with self.lock, self.db:
            yield Context(self.db, self.config, self.clock.now())

    def settle(self):
        """Brings every trip up to date with the clock."""
        with self.work() as ctx:
            places.settle_all(ctx)

    def tick(self):
        """The timer's job: whatever is due, including sending mail."""
        self.settle()
        self.mailer.flush()

    def start(self):
        self._timer = threading.Thread(target=self._run_timer, daemon=True)
        self._timer.start()

    def stop(self):
        self._stopping.set()
        if self._timer:
            self._timer.join()
        with self.lock:
            self.db.close()
        for handler in log.handlers:
            handler.close()

    def _run_timer(self):
        while True:
            try:
                self.tick()
            except Exception:
                log.exception("Timed work failed")
            if self._stopping.wait(TICK_SECONDS):
                return

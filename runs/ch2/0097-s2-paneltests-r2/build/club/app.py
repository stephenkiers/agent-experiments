"""Puts the parts together and runs the timed work."""
import logging
import os
import threading

from . import config, members, places
from .clock import Clock, stamp
from .db import Database
from .mail import Delivery, load_sender
from .operation import Operation
from .wording import Templates


class App:
    TICK = 0.2  # seconds; timed work must happen within 2

    def __init__(self, env):
        data_dir = env.get("DATA_DIR")
        if not data_dir:
            raise config.ConfigError("Set DATA_DIR to the folder for the club's data")
        os.makedirs(data_dir, exist_ok=True)
        self.config = config.load(data_dir)
        sender = load_sender(env.get("MAIL_SENDER") or self.config["mail_sender"], data_dir)

        self.log_handler = logging.FileHandler(os.path.join(data_dir, "server.log"))
        self.log_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logging.getLogger().addHandler(self.log_handler)

        self.clock = Clock(data_dir)
        self.templates = Templates(env.get("TEMPLATES_DIR"))
        self.db = Database(data_dir)
        self.lock = threading.RLock()
        self.delivery = Delivery(self, sender)
        self.stopping = threading.Event()
        self.timer = threading.Thread(target=self._run_timer, daemon=True, name="timer")

        with self.lock, self.db.transaction():
            op = Operation(self)
            if not self.db.one("SELECT 1 FROM members"):
                if not env.get("ORGANISER_EMAIL"):
                    raise config.ConfigError("Set ORGANISER_EMAIL for the first organiser")
                try:
                    members.ensure_first_organiser(op, env["ORGANISER_EMAIL"])
                except Exception:
                    raise config.ConfigError("ORGANISER_EMAIL is not an email address")

    def start(self):
        self.delivery.start()
        self.timer.start()

    def stop(self):
        self.stopping.set()
        self.timer.join(10)
        self.delivery.stop()
        self.db.close()
        logging.getLogger().removeHandler(self.log_handler)
        self.log_handler.close()

    def run(self, work):
        """Do `work(operation)` in a transaction, after catching up with the clock."""
        with self.lock:
            self.tick()
            with self.db.transaction():
                op = Operation(self)
                result = work(op)
                op.flush_notices()
        self.delivery.kick(wait=True)
        return result

    def tick(self):
        """Whatever the passing of time has made due: offers, the late window, reminders."""
        with self.lock:
            now = stamp(self.clock.now())
            for row in self.db.all("SELECT id FROM trips WHERE cancelled = 0 AND starts_at > ?",
                                   now):
                # One transaction each, so a fault in one trip doesn't hold up the others.
                try:
                    with self.db.transaction():
                        op = Operation(self)
                        places.update(op, row["id"])
                        op.flush_notices()
                except Exception:
                    logging.exception("timed work failed for trip %s", row["id"])

    def _run_timer(self):
        while not self.stopping.wait(self.TICK):
            try:
                self.tick()
            except Exception:
                logging.exception("timed work failed")

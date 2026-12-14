"""Wiring the parts together, and the timer that does the timed work."""
import contextlib
import logging
import os
import sys
import threading
import time

from . import config, mail, members, places
from .clock import Clock
from .errors import Refused
from .store import Op, Store
from .web import Server

TICK_SECONDS = 0.5
log = logging.getLogger("club")


class App:
    def __init__(self, data_dir, environ):
        os.makedirs(data_dir, exist_ok=True)
        handler = logging.FileHandler(os.path.join(data_dir, "errors.log"), encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(handler)
        first = environ.get("ORGANISER_EMAIL", "").strip()
        self.config = config.load(data_dir, first, environ)
        self.clock = Clock(data_dir)
        self.store = Store(data_dir)
        try:
            sender = mail.make_sender(self.config.mail_sender, data_dir)
        except Exception as exc:
            raise config.ConfigError(f"MAIL_SENDER cannot be used: {exc}") from exc
        self.mailer = mail.Mailer(self.store, self.config, self.clock, sender)
        with self.operation() as op:
            try:
                members.seed(op, first)
            except Refused:
                raise config.ConfigError(
                    "ORGANISER_EMAIL must be set to an email address on the first start") from None

    @contextlib.contextmanager
    def operation(self):
        with self.store.transaction() as con:
            yield Op(con, self.config, self.clock.now())

    def tick(self):
        with self.operation() as op:
            places.tick(op)

    def start_timers(self):
        def loop():
            while True:
                try:
                    self.tick()
                    self.mailer.nudge()
                except Exception:
                    log.exception("Timed work failed")
                time.sleep(TICK_SECONDS)

        self.mailer.start()
        threading.Thread(target=loop, name="timer", daemon=True).start()


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
    except (KeyError, ValueError):
        print("Set PORT (a number) and DATA_DIR (a folder) before starting.", file=sys.stderr)
        return 2
    try:
        app = App(data_dir, os.environ)
        server = Server(port, app)
    except (config.ConfigError, OSError) as exc:
        log.error("Could not start: %s", exc)
        print(f"Could not start: {exc}", file=sys.stderr)
        return 1
    app.start_timers()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0

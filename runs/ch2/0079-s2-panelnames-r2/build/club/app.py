"""Start-up, and the background threads."""
import os
import sys
import threading
import traceback
from contextlib import contextmanager

from . import config, members, timed
from .api import make_server
from .clock import Clock, iso
from .context import Context
from .db import Database
from .mail import Mailer

TICK_SECONDS = 0.25


class App:
    def __init__(self, data_dir, organiser_email, mail_sender=None):
        os.makedirs(data_dir, exist_ok=True)
        self._error_log = os.path.join(data_dir, "error.log")
        self.config = config.load(data_dir)
        self.clock = Clock(data_dir)
        self.db = Database(data_dir)
        self.mailer = Mailer(data_dir, mail_sender, self.log_error)
        with self.context() as ctx:
            members.ensure_first_organiser(ctx, organiser_email)

    def log_error(self, message):
        entry = f"{iso(self.clock.now())} {message}\n"
        sys.stderr.write(entry)
        with open(self._error_log, "a", encoding="utf-8") as handle:
            handle.write(entry)

    @contextmanager
    def context(self):
        with self.db.transaction() as conn:
            yield Context(conn, self.config, self.clock.now())

    def run_timed_work(self):
        with self.context() as ctx:
            timed.run(ctx, self.mailer)

    def deliver_soon(self):
        """Called after anything that may have queued mail."""
        if self.mailer.immediate:
            self.mailer.deliver_due(self.context)
        else:
            self.mailer.wake.set()

    def start_background(self, stop):
        def every_tick(work, wait):
            while not stop.is_set():
                try:
                    work()
                except Exception:
                    self.log_error("background work failed\n" + traceback.format_exc())
                wait(TICK_SECONDS)

        def send_mail():
            self.mailer.wake.clear()
            self.mailer.deliver_due(self.context)

        for work, wait in ((self.run_timed_work, stop.wait), (send_mail, self.mailer.wake.wait)):
            threading.Thread(target=every_tick, args=(work, wait), daemon=True).start()


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
    except (KeyError, ValueError):
        sys.exit("Set PORT to a port number and DATA_DIR to a folder for the data.")
    try:
        app = App(data_dir, os.environ.get("ORGANISER_EMAIL"), os.environ.get("MAIL_SENDER"))
    except (config.ConfigError, ImportError, ValueError) as error:
        sys.exit(f"Cannot start: {error}")
    server = make_server(app, port)
    app.start_background(threading.Event())
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass

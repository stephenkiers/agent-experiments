"""Puts the pieces together and runs the server."""

import logging
import os
import signal
import sys

from . import booking, reminders, routes, transfer, trips
from .clock import Clock
from .config import ConfigError, load_config, load_environment
from .db import Database
from .mail import Mailer
from .members import ensure_first_organiser
from .outbox import Outbox
from .scheduler import Scheduler, Ticker
from .templates import Templates
from .web import Router, Server

log = logging.getLogger("club")

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "templates")


class App:
    """Everything a handler can reach, as request.app."""

    def __init__(self, env, template_dir=TEMPLATE_DIR):
        """Create the data folder and load it. Raises ConfigError."""
        try:
            os.makedirs(env.data_dir, exist_ok=True)
        except OSError as error:
            raise ConfigError(f"DATA_DIR cannot be created: {error}") from None
        self.env = env
        self.config = load_config(env.data_dir)
        self.clock = Clock(env.data_dir)
        self.db = Database(os.path.join(env.data_dir, "club.sqlite3"))
        with self.db.transaction() as conn:
            if env.import_file:
                self._import(conn, env.import_file)
            if not ensure_first_organiser(conn, env.organiser_email, self.clock.now()):
                raise ConfigError("ORGANISER_EMAIL must be set on the first start")
        self.mailer = Mailer(self.db, self.clock, self.config, Templates(template_dir),
                             Outbox(env.data_dir), env.mail_sender)
        self.scheduler = Scheduler(self.db, self.clock)  # timed jobs: scheduler.add()
        self.scheduler.add(reminders.job(self))
        # Hooks, each hook(app, conn, member_id), run inside the transaction that
        # made the change. on_switched_off also runs when an active member is
        # erased: free their future places here, and take them off trip contacts.
        # on_demoted: a member who is no longer an organiser.
        self.on_switched_off = [trips.remove_contact, booking.release_member]
        self.on_demoted = [trips.remove_contact]
        self.router = Router()
        routes.register(self.router)
        self._threads = []

    def _import(self, conn, path):
        """Only ever into an empty server, so it can stay set across restarts."""
        if not transfer.is_empty(conn):
            log.info("IMPORT_FILE ignored: this server already has data")
            return
        try:
            transfer.load(conn, path, self.config)
        except transfer.ImportFailed as error:
            raise ConfigError(f"IMPORT_FILE cannot be loaded: {error}") from None

    def start_background(self):
        # Separate threads, so a slow mail service cannot delay timed work.
        self._threads = [Ticker("scheduler", self.scheduler.run_due),
                         Ticker("mailer", self.mailer.deliver_due)]
        for thread in self._threads:
            thread.start()

    def stop_background(self):
        for thread in self._threads:
            thread.stop()


def main(environ=os.environ):
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        env = load_environment(environ)
        app = App(env)
    except ConfigError as error:
        print(f"Cannot start: {error}", file=sys.stderr)
        return 1
    try:
        server = Server(("127.0.0.1", env.port), app)
    except OSError as error:
        print(f"Cannot start: PORT {env.port}: {error}", file=sys.stderr)
        return 1
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    app.start_background()
    log.info("listening on 127.0.0.1:%d, data in %s", env.port, env.data_dir)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.stop_background()
    return 0

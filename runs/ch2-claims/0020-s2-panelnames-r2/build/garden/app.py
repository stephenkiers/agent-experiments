"""Reads the configuration and puts the service together."""

import os
import shlex
import sys
import threading
import time
import traceback
from dataclasses import dataclass
from urllib.parse import urlsplit

from . import members, scheduled, settings
from .clock import Clock
from .db import Database
from .mail import Mailer
from .web import make_server

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TICK = 0.5  # seconds; timed work must happen within 2


@dataclass
class Config:
    port: int
    data_dir: str
    treasurer_email: str
    site_url: str
    mail_command: list | None

    @classmethod
    def from_environment(cls, env):
        try:
            port = int(env["PORT"])
            data_dir = env["DATA_DIR"]
        except (KeyError, ValueError):
            raise SystemExit("Set PORT to a port number and DATA_DIR to a folder.")
        site_url = (env.get("SITE_URL") or "https://garden.example").rstrip("/")
        if urlsplit(site_url).scheme not in ("http", "https") or not urlsplit(site_url).netloc:
            raise SystemExit("SITE_URL must be an http or https address.")
        command = shlex.split(env.get("MAIL_COMMAND", "")) or None
        return cls(port, data_dir, env.get("TREASURER_EMAIL", ""), site_url, command)


class App:
    def __init__(self, config):
        self.config = config
        self.db = Database(config.data_dir)
        self.clock = Clock(config.data_dir)
        self.mailer = Mailer(self.db, self.clock, config.data_dir, config.mail_command)
        self.categories = settings.load_categories(os.path.join(PROJECT_DIR, "categories.txt"))
        with self.db.transaction() as conn:
            members.ensure_first_treasurer(conn, config.treasurer_email)
            settings.ensure_defaults(conn)

    def run_due(self):
        with self.db.transaction() as conn:
            scheduled.run_due(self, conn)

    def tick_forever(self):
        while True:
            try:
                self.run_due()
                self.mailer.flush()
            except Exception:  # keep the timer alive
                traceback.print_exc()
            time.sleep(TICK)


def main():
    config = Config.from_environment(os.environ)
    app = App(config)
    server = make_server(app, config.port)
    app.mailer.start()
    threading.Thread(target=app.tick_forever, daemon=True).start()
    print(f"Listening on http://127.0.0.1:{config.port}", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass

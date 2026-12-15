"""Starting the server: settings, data, mail, the background worker and the listener."""

import logging
import os
import sys
import threading
from datetime import timedelta

from .club import Club
from .config import load_config
from .errors import StartupError
from .mail import Mailer, load_sender
from .mailtext import MailText
from .store import Store
from .timeutil import Clock
from .web import Api, Server

log = logging.getLogger("walkclub")

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES_DIR = os.path.join(REPO_ROOT, "templates")
DEFAULT_PORT = 8000
DEFAULT_DATA_DIR = os.path.join(REPO_ROOT, "data")
TICK_SECONDS = 1.0


def build_club(data_dir, environ):
    """Load everything the server needs. Raises StartupError if something is wrong."""
    config = load_config(data_dir)
    store = Store(data_dir)
    clock = Clock(data_dir)
    sender = load_sender(environ.get("MAIL_SENDER", ""), data_dir, clock)
    mailer = Mailer(
        sender,
        store,
        retry_every=timedelta(minutes=config.mail_retry_minutes),
        give_up_after=timedelta(hours=config.mail_retry_hours),
    )
    club = Club(store, config, clock, mailer, MailText(TEMPLATES_DIR))
    club.bootstrap(environ.get("ORGANISER_EMAIL", ""))
    return club


class Worker(threading.Thread):
    """Runs Club.tick() every second: reminders, offers and mail retries happen without any request."""

    def __init__(self, club, interval):
        super().__init__(name="walkclub-worker", daemon=True)
        self._club = club
        self._interval = interval
        self._stopping = threading.Event()

    def run(self):
        while not self._stopping.wait(self._interval):
            try:
                self._club.tick()
            except Exception:
                log.exception("Background work failed; it will be tried again in a second.")

    def stop(self):
        self._stopping.set()


def _port(text):
    if not text:
        return DEFAULT_PORT
    try:
        port = int(text)
    except ValueError:
        port = 0
    if not 1 <= port <= 65535:
        raise StartupError(f"PORT must be a port number from 1 to 65535 (got {text!r}).")
    return port


def _setup_logging(data_dir):
    root = logging.getLogger("walkclub")
    root.setLevel(logging.INFO)
    file_handler = logging.FileHandler(os.path.join(data_dir, "server.log"), encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.addHandler(file_handler)
    console = logging.StreamHandler()
    console.setLevel(logging.WARNING)
    console.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    root.addHandler(console)


def main(environ=None):
    environ = dict(os.environ if environ is None else environ)
    data_dir = environ.get("DATA_DIR") or DEFAULT_DATA_DIR
    try:
        port = _port(environ.get("PORT"))
        os.makedirs(data_dir, exist_ok=True)
        _setup_logging(data_dir)
        club = build_club(data_dir, environ)
        server = Server(("127.0.0.1", port), Api(club))
    except (StartupError, OSError) as error:
        print(f"The server cannot start: {error}", file=sys.stderr)
        return 1

    worker = Worker(club, TICK_SECONDS)
    worker.start()
    log.info("Listening on 127.0.0.1:%d; data in %s", port, data_dir)
    print(f"Listening on http://127.0.0.1:{port} (data in {data_dir})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        worker.stop()
        server.server_close()
    return 0

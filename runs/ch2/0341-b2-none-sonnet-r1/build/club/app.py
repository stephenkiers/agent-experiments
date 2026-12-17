"""Reads the configuration, wires the parts together and serves."""
import logging
import os
import signal
import sys
from pathlib import Path

from . import accounts
from .clock import Clock
from .reminders import Scheduler
from .store import Store
from .web import Server

DEFAULT_LOGIN_URL = "https://club.example/login"


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        port = int(os.environ["PORT"])
        data_dir = Path(os.environ["DATA_DIR"])
        organiser_email = os.environ["ORGANISER_EMAIL"]
    except (KeyError, ValueError) as error:
        sys.exit(f"PORT, DATA_DIR and ORGANISER_EMAIL must be set ({error})")

    os.umask(0o077)  # The data folder holds names, phone numbers and login links.
    clock = Clock(data_dir)
    store = Store(data_dir)
    accounts.ensure_organiser(store, clock, organiser_email)
    store.flush_outbox()  # Anything left unsent by an earlier run.

    server = Server(("127.0.0.1", port), store, clock,
                    os.environ.get("LOGIN_URL", DEFAULT_LOGIN_URL))
    scheduler = Scheduler(store, clock)
    scheduler.start()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    logging.info("Listening on 127.0.0.1:%d", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        scheduler.stop()
        server.server_close()

"""Wires the service together and runs it."""

import logging
import os
import signal
import sys
import threading
from pathlib import Path

from . import members, trips
from .clock import Clock
from .db import Database
from .mail import Outbox
from .web import Server

TICK_SECONDS = 0.25


def run_timed_work(database, clock, outbox, stop):
    """Send reminders as they fall due, and retry any unwritten email."""
    while not stop.is_set():
        try:
            now = clock.now()
            with database.transaction() as db:
                trips.send_due_reminders(db, now)
            outbox.flush()
        except Exception:
            logging.exception("timed work failed; will try again")
        stop.wait(TICK_SECONDS)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        port = int(os.environ["PORT"])
        data_dir = Path(os.environ["DATA_DIR"])
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number) and DATA_DIR (a folder).")

    os.umask(0o077)  # the data includes phone numbers and login links
    data_dir.mkdir(parents=True, exist_ok=True)
    database = Database(data_dir / "club.db")
    with database.transaction() as db:
        members.ensure_organiser(db, os.environ.get("ORGANISER_EMAIL", ""))
    clock = Clock(data_dir)
    outbox = Outbox(database, data_dir)
    server = Server(("127.0.0.1", port), database, clock, outbox)

    stop = threading.Event()
    threading.Thread(
        target=run_timed_work, args=(database, clock, outbox, stop), daemon=True
    ).start()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    logging.info("listening on http://127.0.0.1:%d", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
        # Wait for any transaction in progress before the process ends.
        with database.transaction():
            pass

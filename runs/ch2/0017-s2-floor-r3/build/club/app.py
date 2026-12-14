"""Puts the pieces together: storage, clock, outbox, HTTP server and timed work."""

import logging
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from . import accounts, trips
from .api import Handler
from .clock import Clock
from .db import Database
from .mail import Outbox

TICK_SECONDS = 0.25


class ClubServer(ThreadingHTTPServer):
    request_queue_size = 128  # the default of 5 is too few when sign-ups open
    daemon_threads = True

    def __init__(self, address, db, clock, outbox):
        self.db = db
        self.clock = clock
        self.outbox = outbox
        self._stopping = threading.Event()
        self._timer = threading.Thread(target=self._run_timed_work, daemon=True)
        # Binds the port, and calls server_close() if that fails.
        super().__init__(address, Handler)
        self._timer.start()

    def _run_timed_work(self):
        while not self._stopping.is_set():
            try:
                with self.db.transaction() as conn:
                    trips.send_due_reminders(conn, self.clock.now())
                self.outbox.flush()
            except Exception:
                logging.exception("Timed work failed; will retry")
            self._stopping.wait(TICK_SECONDS)

    def server_close(self):
        self._stopping.set()
        if self._timer.is_alive():
            self._timer.join()
        super().server_close()
        self.db.close()


def create_server(port, data_dir, organiser_email):
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    db = Database(data_dir / "club.db")
    with db.transaction() as conn:
        accounts.ensure_first_organiser(conn, organiser_email)
    clock = Clock(data_dir / "now.txt")
    return ClubServer(("127.0.0.1", port), db, clock, Outbox(db, data_dir))

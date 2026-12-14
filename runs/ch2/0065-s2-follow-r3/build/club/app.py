"""Runs each piece of work as one locked database transaction, then sends its mail."""

import logging
import threading
from dataclasses import dataclass
from datetime import datetime
from sqlite3 import Connection

from . import db, mail
from .clock import Clock
from .config import Config


@dataclass
class Context:
    """What a piece of work needs: the database, the settings and one fixed 'now'."""

    db: Connection
    config: Config
    now: datetime


class App:
    def __init__(self, data_dir, config):
        self.config = config
        self.clock = Clock(data_dir)
        self.outbox = data_dir / "outbox"
        self.outbox.mkdir(exist_ok=True)
        self._db = db.connect(data_dir)
        self._lock = threading.Lock()

    def run(self, work):
        """Call work(ctx). One at a time, so two people can never take the same place."""
        with self._lock:
            with self._db:  # commits, or rolls back if work raises
                result = work(Context(self._db, self.config, self.clock.now()))
            try:
                mail.flush(self._db, self.outbox)
            except OSError:
                # The change is saved and the mail stays queued for the next attempt.
                logging.exception("Could not write mail; will retry")
            return result

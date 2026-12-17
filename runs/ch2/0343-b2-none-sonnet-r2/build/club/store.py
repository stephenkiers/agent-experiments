"""The SQLite database and the one way to use it: `Store.transaction()`."""

import logging
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

from . import mail
from .clock import Clock

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL COLLATE NOCASE,
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    removed   INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS member_email
    ON members (email) WHERE removed = 0;

CREATE TABLE IF NOT EXISTS login_tokens (
    hash       TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members (id),
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash      TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members (id),
    last_used INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS trips (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    title     TEXT NOT NULL,
    starts_at INTEGER NOT NULL,
    places    INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);
-- One queue per trip, in the order people joined. The first `places` rows are
-- going and the rest are waiting, so there is no status to keep in step.
CREATE TABLE IF NOT EXISTS signups (
    seq       INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id   INTEGER NOT NULL REFERENCES trips (id),
    member_id INTEGER NOT NULL REFERENCES members (id),
    reminded  INTEGER NOT NULL DEFAULT 0,
    UNIQUE (trip_id, member_id)
);

-- Mail waiting to be written to the outbox.
CREATE TABLE IF NOT EXISTS mail (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject   TEXT NOT NULL,
    body      TEXT NOT NULL,
    kind      TEXT NOT NULL
);
"""


class Store:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.clock = Clock(self.data_dir)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(
            self.data_dir / "club.db", isolation_level=None, check_same_thread=False
        )
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        """Yield (db, now). All changes, including queued mail, commit together.

        Requests are handled one at a time, which is plenty for a club and means
        two people can never take the same last place.
        """
        with self._lock:
            now = self.clock.now()
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield self._db, now
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise
            try:
                mail.deliver(self._db, self.data_dir)
            except OSError:
                # The change is saved; the mail stays queued and is retried.
                logging.exception("could not write to the outbox")

    def flush_mail(self):
        with self._lock:
            mail.deliver(self._db, self.data_dir)

    def close(self):
        with self._lock:
            self._db.close()

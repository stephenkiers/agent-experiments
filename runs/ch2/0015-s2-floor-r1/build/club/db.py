"""SQLite storage. All access goes through Database.transaction()."""

import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT    NOT NULL,
    name      TEXT    NOT NULL,
    phone     TEXT    NOT NULL,
    organiser INTEGER NOT NULL,
    removed   INTEGER NOT NULL DEFAULT 0  -- kept so past trips still make sense
);
CREATE UNIQUE INDEX IF NOT EXISTS members_email ON members (email) WHERE removed = 0;

CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT    PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members (id),
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT    PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members (id),
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    title     TEXT    NOT NULL,
    starts_at INTEGER NOT NULL,
    places    INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);
-- One queue per trip, in order of id: the first `places` rows are going and
-- the rest are waiting. Nobody's status is stored, so it cannot get out of step.
CREATE TABLE IF NOT EXISTS signups (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id   INTEGER NOT NULL REFERENCES trips (id),
    member_id INTEGER NOT NULL REFERENCES members (id),
    reminded  INTEGER NOT NULL DEFAULT 0,
    UNIQUE (trip_id, member_id)
);
-- Emails waiting to be written to the outbox.
CREATE TABLE IF NOT EXISTS mail (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject   TEXT NOT NULL,
    body      TEXT NOT NULL,
    kind      TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path):
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(
            path, isolation_level=None, check_same_thread=False
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        """One caller at a time; everything is saved, or nothing is.

        This is what stops two people taking the last place.
        """
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield self._connection
                self._connection.execute("COMMIT")
            except BaseException:
                if self._connection.in_transaction:
                    self._connection.execute("ROLLBACK")
                raise

"""SQLite storage. All access goes through Database.transaction()."""
import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL,
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    removed   INTEGER NOT NULL DEFAULT 0  -- kept so past trips still have names
);
CREATE UNIQUE INDEX IF NOT EXISTS members_email
    ON members (email) WHERE removed = 0;

-- Login links and sessions. Only hashes of the secrets are stored.
CREATE TABLE IF NOT EXISTS tokens (
    hash       TEXT PRIMARY KEY,
    kind       TEXT NOT NULL,             -- 'login' or 'session'
    member_id  INTEGER NOT NULL REFERENCES members (id),
    expires_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS trips (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    title     TEXT NOT NULL,
    starts_at INTEGER NOT NULL,
    places    INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);

-- One row per person on a trip. Whether they are going or waiting is not
-- stored: in order of id, the first `trips.places` are going.
CREATE TABLE IF NOT EXISTS signups (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id      INTEGER NOT NULL REFERENCES trips (id),
    member_id    INTEGER NOT NULL REFERENCES members (id),
    reminded_for INTEGER,                 -- start time last reminded about
    UNIQUE (trip_id, member_id)
);

-- Emails are queued in the same transaction as the change they report.
CREATE TABLE IF NOT EXISTS mail (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    filename  TEXT NOT NULL,
    recipient TEXT NOT NULL,
    subject   TEXT NOT NULL,
    body      TEXT NOT NULL,
    kind      TEXT NOT NULL
);
"""


class Database:
    def __init__(self, data_dir):
        os.makedirs(data_dir, exist_ok=True)
        self._connection = sqlite3.connect(
            os.path.join(data_dir, "club.db"),
            check_same_thread=False,
            isolation_level=None,  # we issue BEGIN/COMMIT ourselves
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.executescript(SCHEMA)
        self._lock = threading.Lock()

    def close(self):
        with self._lock:
            self._connection.close()

    @contextmanager
    def transaction(self):
        """One change at a time: commits on success, rolls back on any error.

        The single lock is what stops two people taking the last place. It is
        plenty fast enough for a club of this size. Do not nest.
        """
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield self._connection
                self._connection.execute("COMMIT")
            except BaseException:
                self._connection.execute("ROLLBACK")
                raise

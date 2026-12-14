"""SQLite storage. All access goes through `Database.transaction()`."""

import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT,               -- NULL once the member has been removed
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    removed   INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS members_email ON members(email);

CREATE TABLE IF NOT EXISTS login_tokens (
    hash      TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members(id),
    expires   INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash      TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members(id),
    expires   INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS trips (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    title     TEXT NOT NULL,
    starts_at INTEGER NOT NULL,
    places    INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);
-- One queue per trip, ordered by id. The first `places` rows are going and the
-- rest are waiting, so a place that falls free passes to the next in line.
CREATE TABLE IF NOT EXISTS signups (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id   INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    reminded  INTEGER NOT NULL DEFAULT 0,
    UNIQUE (trip_id, member_id)
);

-- Mail waiting to be written to the outbox. Queued in the same transaction as
-- the change it reports, so neither can happen without the other.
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
    """One connection shared by all threads, one transaction at a time.

    That is ample for a club of a few hundred, and it means two people can
    never be given the same last place.
    """

    def __init__(self, path):
        self._conn = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)
        self._lock = threading.Lock()

    @contextmanager
    def transaction(self):
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
                self._conn.execute("COMMIT")
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise

    def close(self):
        with self._lock:
            self._conn.close()

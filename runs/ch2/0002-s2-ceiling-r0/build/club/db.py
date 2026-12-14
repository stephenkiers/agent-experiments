"""SQLite storage. One connection, one lock: every change is made one at a time."""

import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,      -- lower case, no spaces
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active    INTEGER NOT NULL           -- 0 once removed from the club
);
CREATE TABLE IF NOT EXISTS trips (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    title     TEXT NOT NULL,
    starts_at REAL NOT NULL,
    places    INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    alerted   INTEGER NOT NULL DEFAULT 0 -- organisers told about an empty place
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id   INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
-- One member, with any guests. The id gives the order of the waiting list.
CREATE TABLE IF NOT EXISTS bookings (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id       INTEGER NOT NULL REFERENCES trips(id),
    member_id     INTEGER NOT NULL REFERENCES members(id),
    guests        TEXT NOT NULL,         -- JSON list of names
    status        TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    offer         TEXT CHECK (offer IN ('held', 'open')),
    offer_expires REAL,
    told          INTEGER NOT NULL DEFAULT 0, -- sent an offer, not yet told it has gone
    lapsed        INTEGER NOT NULL DEFAULT 0, -- let a held offer run out
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminders (
    trip_id   INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS log (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    at           REAL NOT NULL,
    by_email     TEXT NOT NULL,
    action       TEXT NOT NULL,
    member_email TEXT,
    trip_id      INTEGER
);
CREATE TABLE IF NOT EXISTS mail (        -- waiting to be sent, or failed
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    at      REAL NOT NULL,
    message TEXT NOT NULL,
    status  TEXT NOT NULL CHECK (status IN ('pending', 'failed')),
    error   TEXT
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at REAL NOT NULL);
"""


class Database:
    def __init__(self, path):
        self.lock = threading.RLock()
        self._connection = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._connection.row_factory = sqlite3.Row
        # A confirmed change must survive the server being killed.
        self._connection.execute("PRAGMA journal_mode=WAL")
        self._connection.execute("PRAGMA synchronous=FULL")
        self._connection.execute("PRAGMA foreign_keys=ON")
        self._connection.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        with self.lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield
                self._connection.execute("COMMIT")
            except BaseException:
                self._connection.execute("ROLLBACK")
                raise

    def all(self, sql, *args):
        with self.lock:
            return self._connection.execute(sql, args).fetchall()

    def one(self, sql, *args):
        with self.lock:
            return self._connection.execute(sql, args).fetchone()

    def run(self, sql, *args):
        """Run a change and return the id of any new row."""
        with self.lock:
            return self._connection.execute(sql, args).lastrowid

    def close(self):
        with self.lock:
            self._connection.close()

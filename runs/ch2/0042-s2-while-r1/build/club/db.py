"""SQLite storage. All access happens inside Database.transaction()."""
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL,            -- as entered, used to send mail
    email_key TEXT NOT NULL UNIQUE,     -- lower case, no spaces, used to compare
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active    INTEGER NOT NULL DEFAULT 1 -- removed members are switched off, not deleted
);
CREATE TABLE IF NOT EXISTS trips (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT NOT NULL,
    starts_at     TEXT NOT NULL,
    places        INTEGER NOT NULL,
    meeting_point TEXT NOT NULL DEFAULT '',
    description   TEXT NOT NULL DEFAULT '',
    cancelled     INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id   INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members,
    PRIMARY KEY (trip_id, member_id)
);
-- One row per member per trip, covering their guest too. id gives waiting list order.
CREATE TABLE IF NOT EXISTS bookings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id    INTEGER NOT NULL REFERENCES trips,
    member_id  INTEGER NOT NULL REFERENCES members,
    guest_name TEXT,
    going      INTEGER NOT NULL,         -- 1 has a place, 0 waiting
    reminded   INTEGER NOT NULL DEFAULT 0,
    UNIQUE (trip_id, member_id)
);
-- Login tokens and sessions. Only a hash of each secret is kept.
CREATE TABLE IF NOT EXISTS credentials (
    hash      TEXT PRIMARY KEY,
    kind      TEXT NOT NULL,             -- 'login' or 'session'
    member_id INTEGER NOT NULL REFERENCES members,
    expires   TEXT NOT NULL
);
-- Mail queued in the same transaction as the change that caused it.
CREATE TABLE IF NOT EXISTS outbox (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path):
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)

    def close(self):
        self._conn.close()

    @contextmanager
    def transaction(self):
        """One caller at a time; commits on success, rolls back on any exception.

        At a club's size this is plenty, and it means two people can never
        take the same last place.
        """
        with self._lock, self._conn:
            yield self._conn

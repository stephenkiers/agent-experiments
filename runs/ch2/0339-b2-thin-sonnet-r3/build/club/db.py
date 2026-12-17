"""SQLite storage. All access happens inside `Database.transaction()`."""

import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL UNIQUE,
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active    INTEGER NOT NULL DEFAULT 1      -- removed members are kept, switched off
);
CREATE TABLE IF NOT EXISTS tokens (
    hash      TEXT PRIMARY KEY,
    kind      TEXT NOT NULL,                  -- 'login' or 'session'
    member_id INTEGER NOT NULL REFERENCES members(id),
    expires   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    title             TEXT NOT NULL,
    starts_at         TEXT NOT NULL,
    places            INTEGER NOT NULL,
    description       TEXT NOT NULL DEFAULT '',
    meeting_point     TEXT NOT NULL DEFAULT '',
    cancelled         INTEGER NOT NULL DEFAULT 0,
    alert_checked_for TEXT,                   -- start time the empty-place check ran for
    alert_sent        INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id   INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
-- One booking is a member plus, optionally, their guest. The id gives the
-- queue order, so dropping out and signing up again goes to the back.
CREATE TABLE IF NOT EXISTS bookings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id    INTEGER NOT NULL REFERENCES trips(id),
    member_id  INTEGER NOT NULL REFERENCES members(id),
    guest_name TEXT,
    status     TEXT NOT NULL,                 -- 'going' or 'waiting'
    UNIQUE (trip_id, member_id)
);
-- Kept apart from bookings so that rejoining does not bring a second reminder.
CREATE TABLE IF NOT EXISTS reminded (
    trip_id   INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
-- Mail waiting to be written to the outbox, saved with the change that caused it.
CREATE TABLE IF NOT EXISTS mail (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject   TEXT NOT NULL,
    body      TEXT NOT NULL,
    kind      TEXT NOT NULL
);
"""


class Database:
    def __init__(self, data_dir):
        os.makedirs(data_dir, exist_ok=True)
        self._conn = sqlite3.connect(
            os.path.join(data_dir, "club.db"), check_same_thread=False
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)
        self._lock = threading.RLock()

    def close(self):
        with self._lock:
            self._conn.close()

    @contextmanager
    def transaction(self):
        """One change at a time; committed on success, rolled back on error."""
        with self._lock, self._conn:
            yield self._conn

"""SQLite storage. One connection, and one lock so changes happen one at a time."""

import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,   -- lower case, no spaces
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1 -- removed members are switched off, never deleted
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
-- At most one row per member per trip; it is reused if they sign up again.
CREATE TABLE IF NOT EXISTS bookings (
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting', 'out')),
    queue_number INTEGER NOT NULL,    -- order of joining
    guests TEXT NOT NULL,             -- JSON list of names
    reminded INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT NOT NULL,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL,
    trip_id INTEGER,                  -- the trip it is about, if any
    reply_to TEXT NOT NULL,           -- JSON list, may be empty
    queued_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,         -- no retries after this
    next_attempt_at TEXT,             -- NULL once sent or given up
    attempts INTEGER NOT NULL DEFAULT 0,
    last_attempt_at TEXT,
    error TEXT,
    sent_at TEXT
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    actor_id INTEGER,                 -- NULL when the service did it itself
    action TEXT NOT NULL,
    trip_id INTEGER,
    member_id INTEGER,
    detail TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path):
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._connection.row_factory = sqlite3.Row
        self._connection.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        """Everything inside happens completely or not at all."""
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield self._connection
                self._connection.execute("COMMIT")
            except BaseException:
                self._connection.execute("ROLLBACK")
                raise

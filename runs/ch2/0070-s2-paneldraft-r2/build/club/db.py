"""The SQLite database, DATA_DIR/club.db."""

import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,     -- lower case, no spaces
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,  -- removed members are kept, switched off
    added_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (
    email_key TEXT NOT NULL,
    at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
-- The id gives the waiting list its first come, first served order.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guests TEXT NOT NULL,               -- JSON list of names
    UNIQUE (trip_id, member_id)
);
-- Which start time each person has been reminded about.
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    starts_at TEXT NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT NOT NULL,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL,
    reply_to TEXT,                      -- JSON list, or NULL
    trip_id INTEGER,
    member_id INTEGER,
    created_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TEXT,
    sent_at TEXT,
    gave_up INTEGER NOT NULL DEFAULT 0,
    error TEXT
);
CREATE INDEX IF NOT EXISTS mail_unsent ON mail (id) WHERE sent_at IS NULL;
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    actor_id INTEGER,                   -- NULL for things the service did itself
    action TEXT NOT NULL,
    trip_id INTEGER,
    member_id INTEGER,
    details TEXT NOT NULL
);
"""


class Database:
    """One connection shared by all threads; `transaction` takes turns."""

    def __init__(self, data_dir):
        self._conn = sqlite3.connect(
            os.path.join(data_dir, "club.db"), isolation_level=None, check_same_thread=False
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._lock = threading.RLock()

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

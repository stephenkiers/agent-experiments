"""SQLite storage. One connection, used by one thread at a time."""

import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,      -- lower case, no spaces
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1    -- members are switched off, never deleted
);
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at INTEGER NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    announced_free INTEGER NOT NULL DEFAULT 0,  -- free places the waiting list has been told of
    meeting_point TEXT NOT NULL DEFAULT '',
    reserve_limit INTEGER                       -- most bookings waiting; NULL for no limit
);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,       -- also the order of the waiting list
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    offered INTEGER NOT NULL DEFAULT 0,
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminders (          -- who has had one for the trip's current time
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS mail (               -- waiting to be sent, or failed
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL,
    reply_to TEXT NOT NULL,
    trip_id INTEGER,
    retrying INTEGER NOT NULL DEFAULT 1,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_try_at INTEGER NOT NULL DEFAULT 0,
    first_failed_at INTEGER,
    last_tried_at INTEGER,
    error TEXT
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at INTEGER NOT NULL, by_email TEXT, action TEXT NOT NULL, member_email TEXT, trip_id INTEGER
);
"""


class Database:
    def __init__(self, data_dir):
        self._connection = sqlite3.connect(
            os.path.join(data_dir, "club.db"), check_same_thread=False, isolation_level=None)
        self._connection.row_factory = sqlite3.Row
        self._connection.executescript(SCHEMA)
        self._upgrade()
        self._lock = threading.RLock()

    def _upgrade(self):
        """Add what a database made by an earlier version lacks."""
        columns = {row["name"] for row in self._connection.execute("PRAGMA table_info(trips)")}
        if "meeting_point" not in columns:
            self._connection.execute(
                "ALTER TABLE trips ADD COLUMN meeting_point TEXT NOT NULL DEFAULT ''")
        if "reserve_limit" not in columns:
            self._connection.execute("ALTER TABLE trips ADD COLUMN reserve_limit INTEGER")

    @contextmanager
    def transaction(self):
        """Everything inside happens completely or not at all."""
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield
                self._connection.execute("COMMIT")
            except BaseException:
                self._connection.execute("ROLLBACK")
                raise

    def run(self, sql, *values):
        with self._lock:
            return self._connection.execute(sql, values)

    def all(self, sql, *values):
        with self._lock:
            return self._connection.execute(sql, values).fetchall()

    def one(self, sql, *values):
        with self._lock:
            return self._connection.execute(sql, values).fetchone()

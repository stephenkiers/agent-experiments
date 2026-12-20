"""SQLite storage. One connection, one lock: a club this size never needs more."""
import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    meeting_point TEXT NOT NULL DEFAULT '',
    reserve_limit INTEGER  -- NULL for no limit on the waiting list
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
-- id order is sign-up order, which is the waiting-list order.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    offered INTEGER NOT NULL DEFAULT 0,
    UNIQUE (trip_id, member_id)
);
-- The trip time each person was last reminded about.
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    starts_at TEXT NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS link_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL,
    reply_to TEXT,
    sent_at TEXT,
    first_failed_at TEXT,
    last_tried_at TEXT,
    next_try_at TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    gave_up INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS mail_unsent ON mail (id) WHERE sent_at IS NULL;
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    by TEXT,
    action TEXT NOT NULL,
    member TEXT,
    trip_id INTEGER
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class Database:
    def __init__(self, data_dir):
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(
            os.path.join(data_dir, "club.db"), isolation_level=None, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._connection.executescript(SCHEMA)
        self._upgrade()

    def _upgrade(self):
        """Add what a database made by an earlier version does not have yet."""
        columns = [row["name"] for row in self.all("PRAGMA table_info(trips)")]
        if "meeting_point" not in columns:
            self.run("ALTER TABLE trips ADD COLUMN meeting_point TEXT NOT NULL DEFAULT ''")
        if "reserve_limit" not in columns:
            self.run("ALTER TABLE trips ADD COLUMN reserve_limit INTEGER")

    @contextmanager
    def transaction(self):
        """Everything inside happens completely or not at all, and nothing else runs meanwhile."""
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

    def close(self):
        with self._lock:
            self._connection.close()

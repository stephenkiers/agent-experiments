"""SQLite storage. One connection, used by one transaction at a time."""

import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1       -- removed members are kept for history
);
CREATE TABLE IF NOT EXISTS login_tokens (
    token TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    session TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    details TEXT NOT NULL DEFAULT '',
    cancelled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members,
    PRIMARY KEY (trip_id, member_id)
);
-- A member and their guest are one booking. Waiting order is id order.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members,
    guest_name TEXT,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    offered INTEGER NOT NULL DEFAULT 0,     -- told of a free place in the late window
    UNIQUE (trip_id, member_id)
);
-- One row per reminder ever sent, so that none is sent twice.
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    trip_date TEXT NOT NULL,                -- a trip moved to a new date reminds again
    PRIMARY KEY (trip_id, member_id, trip_date)
);
-- Mail is queued here in the same transaction as the change it reports.
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content TEXT NOT NULL,
    delivered INTEGER NOT NULL DEFAULT 0
);
"""


class Store:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield self.db
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise

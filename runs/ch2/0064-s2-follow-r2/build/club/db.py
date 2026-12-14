"""SQLite storage. All access goes through Database.transaction()."""

import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1     -- removed members are kept for trip history
);
CREATE TABLE IF NOT EXISTS credentials (  -- login links and sessions, hashed
    hash TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    member_id INTEGER NOT NULL REFERENCES members(id),
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at INTEGER NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    offered_free INTEGER NOT NULL DEFAULT 0,  -- free places the waiting list was last told about
    empty_alert_sent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS bookings (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,    -- queue order
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,                          -- a guest takes a second place
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS outbox (           -- mail committed but not yet written to a file
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL
);
"""


class Database:
    def __init__(self, data_dir):
        os.makedirs(data_dir, exist_ok=True)
        self.connection = sqlite3.connect(
            os.path.join(data_dir, "club.db"),
            isolation_level=None, check_same_thread=False, timeout=10,
        )
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.executescript(SCHEMA)
        self.lock = threading.RLock()

    def close(self):
        self.connection.close()

    @contextmanager
    def transaction(self):
        with self.lock:
            self.connection.execute("BEGIN IMMEDIATE")
            try:
                yield self.connection
                self.connection.execute("COMMIT")
            except BaseException:
                self.connection.execute("ROLLBACK")
                raise

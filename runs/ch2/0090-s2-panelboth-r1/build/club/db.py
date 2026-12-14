"""SQLite storage. One connection and one lock: every change is a single transaction.

That makes "who gets the last place" trivially correct, and a change that has been
answered is on disk, so it survives the server being killed.
"""
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT,                      -- NULL once erased
    email_key TEXT UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    erased INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,  -- order of joining, so the queue order
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    offer_sent INTEGER NOT NULL DEFAULT 0,
    UNIQUE (trip_id, member_id)
);
-- Who has had the reminder for a trip's current start time.
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    by_id INTEGER NOT NULL REFERENCES members(id),
    action TEXT NOT NULL,
    member_id INTEGER REFERENCES members(id),
    trip_id INTEGER REFERENCES trips(id)
);
-- Mail not yet delivered. Delivered mail is removed.
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT NOT NULL,
    recipient TEXT NOT NULL,
    member_id INTEGER,               -- the recipient, when a member
    about_id INTEGER,                -- the member a notice to organisers is about
    trip_id INTEGER,
    kind TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    reply_to TEXT,                   -- JSON list
    created_at TEXT NOT NULL,
    expires_at TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TEXT NOT NULL,
    last_error TEXT,
    gave_up INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members(id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members(id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (
    email_key TEXT NOT NULL,
    at TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.connection = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA synchronous = FULL")
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.executescript(SCHEMA)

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

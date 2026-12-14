"""The SQLite database in DATA_DIR."""
import os
import sqlite3
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    organiser_since TEXT,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS login_tokens (
    token TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    cancel_reason TEXT,
    offer_booking_id INTEGER,           -- who is being offered a lone place, and since when
    offer_made_at TEXT,
    announced INTEGER NOT NULL DEFAULT 0  -- late window: free places the waiting list knows of
);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,  -- also the order of the waiting list
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    going INTEGER NOT NULL DEFAULT 0,
    guest_name TEXT,
    passed INTEGER NOT NULL DEFAULT 0,     -- let an offer of the current lone place run out
    told INTEGER NOT NULL DEFAULT 0,       -- late window: free places they were emailed about
    reminded_for TEXT,                     -- the start time they have been reminded of
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER,                     -- the address is looked up when sending
    to_address TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL,
    reply_to TEXT NOT NULL,
    trip_id INTEGER,
    created_at TEXT NOT NULL,
    expires_at TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_attempt_at TEXT,
    gave_up INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    actor_id INTEGER,
    action TEXT NOT NULL,
    trip_id INTEGER,
    member_id INTEGER,
    detail TEXT NOT NULL
);
"""


class Database:
    """One connection. Callers serialise access with the application lock."""

    def __init__(self, data_dir):
        self.connection = sqlite3.connect(os.path.join(data_dir, "club.db"),
                                          check_same_thread=False, isolation_level=None)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)

    def all(self, sql, *args):
        return self.connection.execute(sql, args).fetchall()

    def one(self, sql, *args):
        return self.connection.execute(sql, args).fetchone()

    def run(self, sql, *args):
        return self.connection.execute(sql, args).lastrowid

    @contextmanager
    def transaction(self):
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.connection.execute("ROLLBACK")
            raise
        self.connection.execute("COMMIT")

    def close(self):
        self.connection.close()

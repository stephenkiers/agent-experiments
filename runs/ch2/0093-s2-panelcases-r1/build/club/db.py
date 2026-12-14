"""SQLite storage. One connection, used by one thread at a time."""
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1
);
-- Login links and sessions are stored only as hashes.
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    cancelled INTEGER NOT NULL DEFAULT 0,
    cancel_reason TEXT NOT NULL DEFAULT '',
    offered_free INTEGER NOT NULL DEFAULT 0  -- free places last announced in the late window
);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id));
-- One row per member on a trip or its waiting list. The id gives the queue order.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    guest_name TEXT,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    offered INTEGER NOT NULL DEFAULT 0,   -- sent the current late-window offer
    hold_until TEXT,                      -- a place is held for this member alone
    lapsed INTEGER NOT NULL DEFAULT 0,    -- let a held place go
    reminded_for TEXT,                    -- trip start time of the reminder sent
    UNIQUE (trip_id, member_id)
);
-- Mail not yet delivered. Rows are deleted once sent.
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER,
    address TEXT NOT NULL,
    kind TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    trip_id INTEGER,
    booking_id INTEGER,
    token_hash TEXT,
    starts_at TEXT,
    created TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    first_failed TEXT,
    next_try TEXT,
    status TEXT NOT NULL DEFAULT 'pending'  -- pending, failed, not_sent
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    actor_id INTEGER,       -- NULL when the service did it by itself
    action TEXT NOT NULL,
    trip_id INTEGER,
    member_id INTEGER,
    details TEXT NOT NULL DEFAULT ''
);
"""


class Database:
    def __init__(self, data_dir):
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(Path(data_dir) / "club.db",
                                     isolation_level=None, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        """Everything inside is saved together, or not at all."""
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

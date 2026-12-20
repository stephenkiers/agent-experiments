"""SQLite storage. All access goes through Database.transaction(), one at a time."""
import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT,                      -- NULL once erased
    email_key TEXT UNIQUE,           -- lower case, no spaces
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    hidden INTEGER NOT NULL DEFAULT 0,
    erased INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS login_tokens (hash TEXT PRIMARY KEY, member_id INTEGER, expires REAL);
CREATE TABLE IF NOT EXISTS sessions (hash TEXT PRIMARY KEY, member_id INTEGER, expires REAL);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT, at REAL);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at REAL NOT NULL,
    places INTEGER NOT NULL,
    meeting_point TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    cancelled INTEGER NOT NULL DEFAULT 0,
    cancel_reason TEXT,
    empty_checked INTEGER NOT NULL DEFAULT 0,  -- the empty-place alert time has been dealt with
    reserve_limit INTEGER                      -- most bookings on the waiting list; NULL: no limit
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER, member_id INTEGER, PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS signups (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,     -- order of joining: first come, first served
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    offered INTEGER NOT NULL DEFAULT 0,        -- has been emailed about a late free place
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER, member_id INTEGER, PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS mail (              -- not yet sent; rows are deleted once sent
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_name TEXT NOT NULL,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL,
    reply_to TEXT NOT NULL,
    member_id INTEGER,                         -- who it is to
    about_id INTEGER,                          -- another member it names
    trip_id INTEGER,
    trip_starts REAL,
    attempts INTEGER NOT NULL DEFAULT 0,
    first_failed_at REAL,
    last_error TEXT,
    next_attempt_at REAL                       -- NULL once we have given up
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at REAL, by_id INTEGER, action TEXT, member_id INTEGER, trip_id INTEGER
);
"""


class Database:
    def __init__(self, data_dir):
        self._conn = sqlite3.connect(
            os.path.join(data_dir, "club.db"), check_same_thread=False, isolation_level=None
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._upgrade()
        self._lock = threading.RLock()

    def _upgrade(self):
        """Add columns that a database made by an earlier version does not have."""
        columns = {row["name"] for row in self._conn.execute("PRAGMA table_info(trips)")}
        if "reserve_limit" not in columns:
            self._conn.execute("ALTER TABLE trips ADD COLUMN reserve_limit INTEGER")

    @contextmanager
    def transaction(self):
        """Yield the connection; commit on success, undo everything on any exception."""
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
                self._conn.execute("COMMIT")
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise


def one(conn, sql, *args):
    return conn.execute(sql, args).fetchone()


def all_rows(conn, sql, *args):
    return conn.execute(sql, args).fetchall()


def record(conn, at, by_id, action, member_id=None, trip_id=None):
    """Add to the record organisers can read. Nothing ever changes or deletes these."""
    conn.execute(
        "INSERT INTO log (at, by_id, action, member_id, trip_id) VALUES (?, ?, ?, ?, ?)",
        (at, by_id, action, member_id, trip_id),
    )

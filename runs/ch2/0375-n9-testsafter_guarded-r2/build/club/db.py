"""SQLite storage. All access happens inside `transaction()`, one at a time."""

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
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    meeting_point TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    cancelled INTEGER NOT NULL DEFAULT 0,
    cancel_reason TEXT,
    offer_open INTEGER NOT NULL DEFAULT 0,
    empty_alert_sent INTEGER NOT NULL DEFAULT 0,
    reserve_limit INTEGER              -- NULL: no limit on the waiting list
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS signups (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,   -- order of joining
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    offered INTEGER NOT NULL DEFAULT 0,      -- told of a late free place
    reminded INTEGER NOT NULL DEFAULT 0,
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    by_id INTEGER,
    action TEXT NOT NULL,
    member_id INTEGER,
    trip_id INTEGER
);
-- Mail waiting to be sent, or that failed. Sent mail is deleted.
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ref TEXT NOT NULL,               -- unique name, used for the outbox file
    member_id INTEGER NOT NULL,      -- recipient (0: the club contact)
    about_id INTEGER,                -- member named in the text, if not the recipient
    trip_id INTEGER,
    trip_starts_at TEXT,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL,
    reply_to TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    first_failed_at TEXT,
    last_error TEXT,
    next_attempt TEXT                -- NULL: given up
);
"""


class Database:
    def __init__(self, path):
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._upgrade()

    def _upgrade(self):
        """Add columns that a database made by an older version lacks."""
        columns = {row["name"] for row in self._conn.execute("PRAGMA table_info(trips)")}
        if "reserve_limit" not in columns:
            self._conn.execute("ALTER TABLE trips ADD COLUMN reserve_limit INTEGER")

    @contextmanager
    def transaction(self):
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise
            self._conn.execute("COMMIT")

    def close(self):
        with self._lock:
            self._conn.close()


def one(conn, sql, *args):
    return conn.execute(sql, args).fetchone()


def all_rows(conn, sql, *args):
    return conn.execute(sql, args).fetchall()

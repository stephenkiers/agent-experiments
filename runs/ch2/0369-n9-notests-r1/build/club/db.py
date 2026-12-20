"""The SQLite database (DATA_DIR/club.db) and how to work with it.

One connection is shared by all threads; `transaction()` holds a lock, so
only one piece of work touches the data at a time. That is ample for a club.
"""
import contextlib
import os
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT,                      -- NULL once erased
    email_key TEXT UNIQUE,           -- lower case, no spaces
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    erased INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    cancel_reason TEXT NOT NULL DEFAULT '',
    schedule_version INTEGER NOT NULL DEFAULT 1,  -- goes up when starts_at changes
    meeting_point TEXT NOT NULL DEFAULT '',
    reserve_limit INTEGER              -- longest waiting list; NULL is no limit
);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
-- A member's place on a trip or on its waiting list. The id gives queue order.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    offer_kind TEXT,          -- 'claim' (theirs alone) or 'late' (first to accept)
    offer_expires_at TEXT,
    passed INTEGER NOT NULL DEFAULT 0,  -- let an offer lapse
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, schedule_version INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id, schedule_version)
);
-- Mail not yet sent. Rows are deleted once the sender has taken them.
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT NOT NULL,
    member_id INTEGER,        -- recipient, if a member
    about_id INTEGER,         -- another member named in the text
    trip_id INTEGER,
    to_address TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    first_failed_at TEXT,
    last_error TEXT,
    next_try_at TEXT NOT NULL,
    gave_up INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL, actor_id INTEGER NOT NULL, action TEXT NOT NULL,
    member_id INTEGER, trip_id INTEGER
);
"""


class Database:
    def __init__(self, data_dir):
        os.makedirs(data_dir, exist_ok=True)
        self.lock = threading.RLock()
        self.connection = sqlite3.connect(
            os.path.join(data_dir, "club.db"),
            timeout=30, isolation_level=None, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)
        self._upgrade()

    def _upgrade(self):
        """Add what a database made by an earlier version lacks."""
        columns = [row["name"] for row in self.connection.execute("PRAGMA table_info(trips)")]
        if "meeting_point" not in columns:
            self.connection.execute(
                "ALTER TABLE trips ADD COLUMN meeting_point TEXT NOT NULL DEFAULT ''")
        if "reserve_limit" not in columns:
            self.connection.execute("ALTER TABLE trips ADD COLUMN reserve_limit INTEGER")

    @contextlib.contextmanager
    def transaction(self):
        with self.lock:
            self.connection.execute("BEGIN IMMEDIATE")
            try:
                yield self.connection
                self.connection.execute("COMMIT")
            except BaseException:
                self.connection.execute("ROLLBACK")
                raise

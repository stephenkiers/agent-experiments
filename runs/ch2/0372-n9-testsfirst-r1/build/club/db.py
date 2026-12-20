"""SQLite storage in DATA_DIR/club.db."""
import contextlib
import os
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,            -- '' once erased
    email_key TEXT UNIQUE,          -- lower case, no spaces; NULL once erased
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1,
    erased INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    description TEXT NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    cancel_reason TEXT NOT NULL DEFAULT '',
    schedule INTEGER NOT NULL DEFAULT 1,  -- goes up when the date or time changes
    meeting_point TEXT NOT NULL DEFAULT '',
    reserve_limit INTEGER                  -- NULL: no limit on the waiting list
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,  -- also the order of the queue
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    offer_expires_at TEXT,          -- set while this booking holds an offer
    offer_lapsed INTEGER NOT NULL DEFAULT 0,
    told_free INTEGER NOT NULL DEFAULT 0,  -- free places last emailed (late window)
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, schedule INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id, schedule)
);
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mail (   -- waiting to be sent, or failed
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL,
    kind TEXT NOT NULL, reply_to TEXT NOT NULL,
    trip_id INTEGER,
    useless_after TEXT,             -- trip notices are not sent once it starts
    next_attempt TEXT NOT NULL,
    first_failed_at TEXT, attempts INTEGER NOT NULL DEFAULT 0, last_error TEXT,
    retrying INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL, actor_id INTEGER, action TEXT NOT NULL,
    member_id INTEGER, trip_id INTEGER
);
"""


class Database:
    def __init__(self, data_dir):
        os.makedirs(data_dir, exist_ok=True)
        self.conn = sqlite3.connect(os.path.join(data_dir, "club.db"), timeout=10,
                                    check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA secure_delete = ON")   # erased details really go
        self.conn.executescript(SCHEMA)
        self.lock = threading.RLock()
        self._upgrade()

    def _upgrade(self):
        """Add what a database made by an earlier version lacks."""
        with self.transaction() as conn:
            columns = [r["name"] for r in conn.execute("PRAGMA table_info(trips)")]
            if "meeting_point" not in columns:
                conn.execute("ALTER TABLE trips ADD COLUMN meeting_point TEXT NOT NULL DEFAULT ''")
            if "reserve_limit" not in columns:
                conn.execute("ALTER TABLE trips ADD COLUMN reserve_limit INTEGER")

    @contextlib.contextmanager
    def transaction(self):
        """All or nothing, one at a time."""
        with self.lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield self.conn
                self.conn.execute("COMMIT")
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise

    def close(self):
        with self.lock:
            self.conn.close()

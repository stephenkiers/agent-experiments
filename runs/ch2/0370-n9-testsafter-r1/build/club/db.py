"""The SQLite database, DATA_DIR/club.db.

Every change happens inside `transaction()`, so it is saved completely or not at
all, together with the emails and history entries that go with it.
"""
import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT,                       -- NULL once erased
    email_key TEXT UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    erased INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    cancel_reason TEXT NOT NULL DEFAULT '',
    schedule INTEGER NOT NULL DEFAULT 1,  -- goes up when starts_at changes
    meeting_point TEXT NOT NULL DEFAULT '',
    reserve_limit INTEGER             -- most bookings waiting; NULL: no limit
);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS bookings (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('going', 'waiting')),
    guest_name TEXT,
    seq INTEGER NOT NULL,             -- order of joining: first come, first served
    offer_expires_at TEXT,            -- holds the single free place until then
    offer_lapsed INTEGER NOT NULL DEFAULT 0,
    told_free INTEGER NOT NULL DEFAULT 0,  -- late window: told, may accept
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    schedule INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id, schedule)
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (
    email_key TEXT NOT NULL,
    at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mail (     -- not yet sent; rows are deleted once sent
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT NOT NULL,
    to_addr TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL,
    reply_to TEXT NOT NULL,
    trip_id INTEGER,
    member_id INTEGER,                -- the recipient
    about_id INTEGER,                 -- another member the message is about
    expires_at TEXT,                  -- not worth sending from then on
    attempts INTEGER NOT NULL DEFAULT 0,
    first_failed_at TEXT,
    next_attempt_at TEXT,
    last_error TEXT,
    retrying INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    actor_id INTEGER NOT NULL,
    action TEXT NOT NULL,
    trip_id INTEGER,
    member_id INTEGER
);
"""

# Columns added since the first release, for databases that already exist.
ADDED_COLUMNS = (("trips", "meeting_point", "TEXT NOT NULL DEFAULT ''"),
                 ("trips", "reserve_limit", "INTEGER"))


class Database:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "club.db")
        self._lock = threading.Lock()
        connection = self._connect()
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript(SCHEMA)
            for table, column, definition in ADDED_COLUMNS:
                present = {row["name"] for row in
                           connection.execute(f"PRAGMA table_info({table})")}
                if column not in present:
                    connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        finally:
            connection.close()

    def _connect(self):
        connection = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def transaction(self):
        with self._lock:
            connection = self._connect()
            try:
                connection.execute("BEGIN IMMEDIATE")
                try:
                    yield connection
                except BaseException:
                    connection.execute("ROLLBACK")
                    raise
                connection.execute("COMMIT")
            finally:
                connection.close()

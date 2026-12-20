"""SQLite storage. Every change happens inside Database.transaction()."""
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT UNIQUE,              -- NULL once erased
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    erased INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS tokens (      -- login links and sessions, stored hashed
    hash TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    member_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    cancelled INTEGER NOT NULL DEFAULT 0,
    cancel_reason TEXT NOT NULL DEFAULT '',
    meeting_point TEXT NOT NULL DEFAULT '',
    reserve_limit INTEGER                   -- NULL for no limit
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,   -- also the order of the waiting list
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    status TEXT NOT NULL,                   -- 'going' or 'waiting'
    guest_name TEXT,
    offer_expires_at TEXT,                  -- set while a place is offered
    offer_passed INTEGER NOT NULL DEFAULT 0,
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminded (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT NOT NULL,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL,
    reply_to TEXT NOT NULL,
    member_id INTEGER,
    trip_id INTEGER,
    done INTEGER NOT NULL DEFAULT 0,        -- sent, or thrown away as out of date
    attempts INTEGER NOT NULL DEFAULT 0,
    first_failed_at TEXT,
    next_attempt_at TEXT,
    last_error TEXT,
    gave_up INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS mail_pending ON mail (done, gave_up);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    actor_id INTEGER,
    action TEXT NOT NULL,
    member_id INTEGER,
    trip_id INTEGER
);
"""

# Columns added since the first release, for databases made before them.
ADDED = [("trips", "meeting_point", "TEXT NOT NULL DEFAULT ''"),
         ("trips", "reserve_limit", "INTEGER")]


class Database:
    def __init__(self, data_dir):
        Path(data_dir).mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(Path(data_dir) / "club.db", timeout=30,
                                    isolation_level=None, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.lock = threading.RLock()
        self._add_columns()

    def _add_columns(self):
        with self.transaction() as conn:
            for table, column, definition in ADDED:
                if column not in [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    @contextmanager
    def transaction(self):
        with self.lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield self.conn
                self.conn.execute("COMMIT")
            except BaseException:
                if self.conn.in_transaction:
                    self.conn.execute("ROLLBACK")
                raise

    def close(self):
        self.conn.close()

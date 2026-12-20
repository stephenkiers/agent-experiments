"""SQLite storage. All access happens while holding App.lock."""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    meeting_point TEXT NOT NULL DEFAULT '',
    reserve_limit INTEGER  -- longest waiting list; NULL: no limit
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
-- A higher id joined later, so ids give the waiting-list order.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    offered INTEGER NOT NULL DEFAULT 0,  -- already emailed about the free place
    UNIQUE (trip_id, member_id)
);
-- Kept apart from bookings so that rejoining does not bring a second reminder.
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS link_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
-- Mail waiting to be sent, or that failed. Rows are deleted once sent.
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL,
    trip_id INTEGER,
    member_id INTEGER,
    trip_time TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    first_failed_at TEXT,
    last_tried_at TEXT,
    next_try_at TEXT NOT NULL,
    error TEXT,
    retrying INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    by_email TEXT,  -- NULL: the service did it by itself
    action TEXT NOT NULL,
    member_email TEXT,
    trip_id INTEGER
);
"""


def _upgrade(db):
    """Add what a database made by an earlier version lacks."""
    columns = [row["name"] for row in db.execute("PRAGMA table_info(trips)")]
    if "meeting_point" not in columns:
        db.execute("ALTER TABLE trips ADD COLUMN meeting_point TEXT NOT NULL DEFAULT ''")
    if "reserve_limit" not in columns:
        db.execute("ALTER TABLE trips ADD COLUMN reserve_limit INTEGER")


def connect(path):
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    _upgrade(db)
    return db

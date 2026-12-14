"""SQLite storage."""
import os
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

-- Members are switched off (active = 0), never deleted, to keep trip history.
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1
);

-- Login links and sessions. Only a hash of each secret is kept.
CREATE TABLE IF NOT EXISTS credentials (
    hash TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    member_id INTEGER NOT NULL REFERENCES members(id),
    expires_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS login_requests (email TEXT NOT NULL, at INTEGER NOT NULL);

CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at INTEGER NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    time_version INTEGER NOT NULL DEFAULT 0,   -- goes up when starts_at changes
    empty_alert_sent INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);

-- One row per member and guests. The id is also the order in the queue.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guests TEXT NOT NULL DEFAULT '[]',
    offered_at INTEGER,                        -- latest offer of a free place
    UNIQUE (trip_id, member_id)
);

CREATE TABLE IF NOT EXISTS reminders_sent (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    time_version INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id, time_version)
);

-- Mail is queued in the same transaction as the change that causes it, then
-- written to DATA_DIR/outbox after the commit.
CREATE TABLE IF NOT EXISTS mail_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL
);
"""


def connect(data_dir):
    db = sqlite3.connect(
        os.path.join(data_dir, "club.db"), isolation_level=None, check_same_thread=False
    )
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db

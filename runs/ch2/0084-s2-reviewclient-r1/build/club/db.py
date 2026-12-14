"""Opening the database, its schema, and upgrades from earlier versions."""

from __future__ import annotations

import sqlite3

from .errors import MailErrorCategory

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,      -- email without case or spaces
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1    -- removed members are switched off, never deleted
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS bookings (
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guests TEXT NOT NULL DEFAULT '[]',   -- JSON list of guest names
    seq INTEGER NOT NULL,                -- order of joining (waiting) or getting a place (going)
    PRIMARY KEY (trip_id, member_id)
);
-- One row per reminder queued, so each is sent once. A new trip time earns a new one.
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    starts_at TEXT NOT NULL,
    PRIMARY KEY (trip_id, member_id, starts_at)
);
CREATE TABLE IF NOT EXISTS mail (
    id TEXT PRIMARY KEY,
    recipient TEXT NOT NULL,
    kind TEXT NOT NULL,
    subject TEXT NOT NULL DEFAULT '',
    context TEXT NOT NULL,               -- emptied once sent
    reply_to TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT,                     -- pointless to send after this
    next_attempt_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    error TEXT NOT NULL DEFAULT '',      -- a category, never the mail service's own words
    state TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'sent', 'failed')),
    request_id TEXT NOT NULL DEFAULT ''  -- the request that caused it, for tracing
);
CREATE INDEX IF NOT EXISTS mail_due ON mail (state, next_attempt_at);
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (
    email_key TEXT NOT NULL,
    at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    actor_id INTEGER,                    -- NULL when the service did it by itself
    action TEXT NOT NULL,
    member_id INTEGER,
    trip_id INTEGER,
    details TEXT NOT NULL
);
"""


def _upgrade(conn: sqlite3.Connection) -> None:
    columns = [row["name"] for row in conn.execute("PRAGMA table_info(mail)")]
    if "request_id" not in columns:
        conn.execute("ALTER TABLE mail ADD COLUMN request_id TEXT NOT NULL DEFAULT ''")
        # Earlier versions stored the mail service's raw error text.
        known = [c.value for c in MailErrorCategory] + [""]
        marks = ", ".join("?" * len(known))
        conn.execute(f"UPDATE mail SET error = ? WHERE error NOT IN ({marks})",
                     [MailErrorCategory.UNEXPECTED.value, *known])


def connect(path: str) -> sqlite3.Connection:
    """Open or create the database. Raises sqlite3.Error if the file is not usable."""
    conn = sqlite3.connect(path, check_same_thread=False)
    try:
        conn.row_factory = sqlite3.Row
        conn.executescript(SCHEMA)
        with conn:
            _upgrade(conn)
    except sqlite3.Error:
        conn.close()
        raise
    return conn

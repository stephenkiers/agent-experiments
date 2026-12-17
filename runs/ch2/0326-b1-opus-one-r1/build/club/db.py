"""SQLite storage in ``DATA_DIR/club.db``.

Every request runs inside one transaction that is committed before the reply
is sent, with ``synchronous=FULL``, so a confirmed sign-up survives the server
being killed. Outgoing mail is queued in the same transaction (see mailer.py),
so mail is never lost and never sent for a change that was rolled back.
"""

import os
import sqlite3

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Members are never deleted: switching off sets active = 0, and erasing also
-- wipes name, email and phone (shown afterwards as "Former member").
CREATE TABLE IF NOT EXISTS members (
    id         INTEGER PRIMARY KEY,
    email      TEXT UNIQUE,
    name       TEXT,
    phone      TEXT,
    organiser  INTEGER NOT NULL DEFAULT 0,
    active     INTEGER NOT NULL DEFAULT 1,
    erased     INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

-- Secrets (login tokens, sessions) are stored only as SHA-256 hashes.
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members(id),
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS login_requests (
    email TEXT NOT NULL,
    at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS login_requests_email ON login_requests(email, at);

CREATE TABLE IF NOT EXISTS sessions (
    session_hash TEXT PRIMARY KEY,
    member_id    INTEGER NOT NULL REFERENCES members(id),
    created_at   TEXT NOT NULL,
    expires_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trips (
    id         INTEGER PRIMARY KEY,
    title      TEXT NOT NULL,
    starts_at  TEXT NOT NULL,
    places     INTEGER NOT NULL,
    cancelled  INTEGER NOT NULL DEFAULT 0,
    created_by INTEGER REFERENCES members(id),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id   INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    position  INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);

-- One row per member on a trip, going or waiting. A guest shares the row.
-- The waiting order is queue_seq: lower is earlier.
CREATE TABLE IF NOT EXISTS bookings (
    trip_id    INTEGER NOT NULL REFERENCES trips(id),
    member_id  INTEGER NOT NULL REFERENCES members(id),
    status     TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    queue_seq  INTEGER NOT NULL,
    joined_at  TEXT NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);

-- A reminder is sent once per member per trip start time.
CREATE TABLE IF NOT EXISTS reminders_sent (
    trip_id   INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    starts_at TEXT NOT NULL,
    sent_at   TEXT NOT NULL,
    PRIMARY KEY (trip_id, member_id, starts_at)
);

CREATE TABLE IF NOT EXISTS log (
    id        INTEGER PRIMARY KEY,
    at        TEXT NOT NULL,
    by_id     INTEGER,
    action    TEXT NOT NULL,
    member_id INTEGER,
    trip_id   INTEGER,
    details   TEXT
);

-- Outgoing mail. status: pending, sent, failed (gave up), skipped (too late
-- to be useful, e.g. a reminder for a trip that has started).
CREATE TABLE IF NOT EXISTS mail (
    id              INTEGER PRIMARY KEY,
    to_addr         TEXT NOT NULL,
    subject         TEXT NOT NULL,
    body            TEXT NOT NULL,
    kind            TEXT NOT NULL,
    reply_to        TEXT,
    trip_id         INTEGER,
    not_after       TEXT,
    created_at      TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'pending',
    attempts        INTEGER NOT NULL DEFAULT 0,
    last_error      TEXT,
    next_attempt_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS mail_pending ON mail(status, next_attempt_at);
"""


def connect(data_dir):
    path = os.path.join(data_dir, "club.db")
    conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=FULL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA)
    row = conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
    if row is None:
        conn.execute("INSERT INTO meta(key, value) VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
    return conn


def is_empty(conn):
    return conn.execute("SELECT COUNT(*) FROM members").fetchone()[0] == 0


class Transaction:
    """``with Transaction(conn):`` commits on success, rolls back on error."""

    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        self.conn.execute("BEGIN IMMEDIATE")
        return self.conn

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.conn.execute("COMMIT")
        else:
            self.conn.execute("ROLLBACK")
        return False

"""SQLite storage. One connection, used under one lock (see app.App.transaction)."""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

-- Members are switched off (active = 0), never deleted. Erasing blanks the personal fields.
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT,
    email_key TEXT UNIQUE,              -- lower case, no spaces
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active    INTEGER NOT NULL DEFAULT 1,
    hidden    INTEGER NOT NULL DEFAULT 0,
    erased    INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members(id),
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members(id),
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at INTEGER NOT NULL);

CREATE TABLE IF NOT EXISTS trips (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT NOT NULL,
    starts_at     INTEGER NOT NULL,
    places        INTEGER NOT NULL,
    cancelled     INTEGER NOT NULL DEFAULT 0,
    version       INTEGER NOT NULL DEFAULT 1,   -- goes up when the start time changes
    offer_open    INTEGER NOT NULL DEFAULT 0,   -- a late free place is on offer
    empty_alerted INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id   INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);

-- One row per member on a trip. The id gives the queue order, so leaving and
-- rejoining puts someone at the back.
CREATE TABLE IF NOT EXISTS bookings (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id          INTEGER NOT NULL REFERENCES trips(id),
    member_id        INTEGER NOT NULL REFERENCES members(id),
    status           TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name       TEXT,
    offered          INTEGER NOT NULL DEFAULT 0,  -- told about the open late place
    reminded_version INTEGER NOT NULL DEFAULT 0,  -- trips.version last reminded about
    UNIQUE (trip_id, member_id)
);

-- Outgoing mail. Rows are written in the same transaction as the change they report.
CREATE TABLE IF NOT EXISTS mail (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    key          TEXT NOT NULL,
    kind         TEXT NOT NULL,
    message      TEXT NOT NULL,                  -- JSON as handed to the sender
    member_id    INTEGER,                        -- recipient
    about_id     INTEGER,                        -- another member it names
    trip_id      INTEGER,
    created_at   INTEGER NOT NULL,
    expires_at   INTEGER,                        -- not worth sending after this
    status       TEXT NOT NULL DEFAULT 'pending', -- pending, sent, failed, obsolete
    attempts     INTEGER NOT NULL DEFAULT 0,
    next_attempt INTEGER NOT NULL,
    last_error   TEXT
);
CREATE INDEX IF NOT EXISTS mail_pending ON mail (status, next_attempt);

CREATE TABLE IF NOT EXISTS log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    at         INTEGER NOT NULL,
    actor_id   INTEGER,                          -- null: the service itself
    action     TEXT NOT NULL,
    trip_id    INTEGER,
    member_id  INTEGER,
    guest_name TEXT,
    details    TEXT NOT NULL DEFAULT '{}'        -- no personal data in here
);
"""


def connect(path):
    db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode = WAL")
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db

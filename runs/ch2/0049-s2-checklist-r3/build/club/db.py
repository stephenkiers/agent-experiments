"""SQLite storage."""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,     -- lower case, no spaces
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active    INTEGER NOT NULL DEFAULT 1
);
-- Login links and sessions. Only a hash of each secret is kept.
CREATE TABLE IF NOT EXISTS tokens (
    hash       TEXT PRIMARY KEY,
    kind       TEXT NOT NULL,           -- 'login' or 'session'
    member_id  INTEGER NOT NULL REFERENCES members(id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    title     TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places    INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id   INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
-- The id gives the order of the waiting list.
CREATE TABLE IF NOT EXISTS bookings (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id      INTEGER NOT NULL REFERENCES trips(id),
    member_id    INTEGER NOT NULL REFERENCES members(id),
    status       TEXT NOT NULL,         -- 'going' or 'waiting'
    guest_name   TEXT,
    offered      INTEGER NOT NULL DEFAULT 0,  -- told of a late free place
    reminded_for TEXT,                  -- trip start time last reminded about
    UNIQUE (trip_id, member_id)
);
-- Mail waiting to be written out; saved in the same transaction as its cause.
CREATE TABLE IF NOT EXISTS outbox (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL
);
"""


def connect(path):
    db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db

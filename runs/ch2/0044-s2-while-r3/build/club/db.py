import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active    INTEGER NOT NULL DEFAULT 1   -- removed members are kept, switched off
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash      TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members,
    expires   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash      TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members,
    expires   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    title     TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places    INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);
-- One member and, optionally, their guest. The waiting list is in id order.
CREATE TABLE IF NOT EXISTS bookings (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id      INTEGER NOT NULL REFERENCES trips,
    member_id    INTEGER NOT NULL REFERENCES members,
    status       TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name   TEXT,
    reminded_for TEXT,                     -- the start time a reminder was sent for
    UNIQUE (trip_id, member_id)
);
-- Emails waiting to be written to the outbox.
CREATE TABLE IF NOT EXISTS mail (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject   TEXT NOT NULL,
    body      TEXT NOT NULL,
    kind      TEXT NOT NULL
);
"""


def connect(path):
    # One connection shared between threads; App.lock allows one user at a time.
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db

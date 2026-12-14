"""The SQLite database holding everything the service knows."""

import os
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL UNIQUE,
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active    INTEGER NOT NULL DEFAULT 1      -- removed members are kept, switched off
);
CREATE TABLE IF NOT EXISTS credentials (     -- login link tokens and sessions
    secret    TEXT PRIMARY KEY,
    kind      TEXT NOT NULL,                  -- 'login' or 'session'
    member_id INTEGER NOT NULL REFERENCES members(id),
    expires   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    title     TEXT NOT NULL,
    starts_at TEXT NOT NULL,                  -- UTC, so text order is time order
    places    INTEGER NOT NULL,
    details   TEXT NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id   INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS bookings (        -- a member, plus their guest if any
    id         INTEGER PRIMARY KEY AUTOINCREMENT,  -- also the queue order
    trip_id    INTEGER NOT NULL REFERENCES trips(id),
    member_id  INTEGER NOT NULL REFERENCES members(id),
    status     TEXT NOT NULL,                 -- 'going' or 'waiting'
    guest_name TEXT,
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminders (       -- who has had their reminder
    trip_id   INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS mail_queue (      -- not yet written to the outbox
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL
);
"""


def connect(data_dir):
    # One connection shared by all threads; App's lock lets one in at a time.
    db = sqlite3.connect(os.path.join(data_dir, "club.db"), check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db

"""SQLite storage. One connection, used by one thread at a time (see App.transaction)."""

import os
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1
);
-- Login links and sessions. Only a hash of each secret is kept.
CREATE TABLE IF NOT EXISTS credentials (
    hash TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    member_id INTEGER NOT NULL,
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at INTEGER NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    alert_sent INTEGER NOT NULL DEFAULT 0,
    alert_checked_for INTEGER
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
-- One member on one trip, with any guests. The id gives the order of the queue.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    going INTEGER NOT NULL,
    guests TEXT NOT NULL,
    UNIQUE (trip_id, member_id)
);
-- Who has had a reminder for a trip's current start time.
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
-- Mail waiting to be handed to the sender.
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL,
    trip_id INTEGER,
    expires_at INTEGER
);
"""


def connect(data_dir):
    os.makedirs(data_dir, exist_ok=True)
    conn = sqlite3.connect(
        os.path.join(data_dir, "club.db"), check_same_thread=False, isolation_level=None
    )
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn

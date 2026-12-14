"""The SQLite database that holds everything except the outgoing mail files."""

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL UNIQUE,
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active    INTEGER NOT NULL DEFAULT 1        -- removed members are switched off, never deleted
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    title            TEXT NOT NULL,
    starts_at        TEXT NOT NULL,
    places           INTEGER NOT NULL,
    cancelled        INTEGER NOT NULL DEFAULT 0,
    empty_alert_sent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
-- One row per member on a trip. A guest is part of the member's booking.
CREATE TABLE IF NOT EXISTS bookings (
    trip_id    INTEGER NOT NULL,
    member_id  INTEGER NOT NULL,
    status     TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    queued     INTEGER NOT NULL,                -- order of arrival; lower is earlier
    offered    INTEGER NOT NULL DEFAULT 0,      -- told about a place they can accept
    PRIMARY KEY (trip_id, member_id)
);
-- Kept apart from bookings so that leaving and rejoining does not repeat a reminder.
CREATE TABLE IF NOT EXISTS reminders_sent (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
-- Mail is queued here in the same transaction as the change that caused it.
CREATE TABLE IF NOT EXISTS mail_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL, kind TEXT NOT NULL
);
"""


def connect(data_dir):
    conn = sqlite3.connect(data_dir / "club.db", timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn

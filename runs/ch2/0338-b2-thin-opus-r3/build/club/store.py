"""SQLite storage. One file, `DATA_DIR/club.db`.

Times are stored as text in the form 2027-05-01T08:00:00Z, so they sort and
compare correctly as strings.
"""

import os
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    email       TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    phone       TEXT NOT NULL DEFAULT '',
    organiser   INTEGER NOT NULL DEFAULT 0,
    active      INTEGER NOT NULL DEFAULT 1,   -- 0 = removed from the club
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS login_tokens (
    token       TEXT PRIMARY KEY,
    member_id   INTEGER NOT NULL REFERENCES members(id),
    expires_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token       TEXT PRIMARY KEY,
    member_id   INTEGER NOT NULL REFERENCES members(id),
    expires_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trips (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    title             TEXT NOT NULL,
    description       TEXT NOT NULL DEFAULT '',
    meeting_point     TEXT NOT NULL DEFAULT '',
    starts_at         TEXT NOT NULL,
    places            INTEGER NOT NULL,
    cancelled         INTEGER NOT NULL DEFAULT 0,
    created_by        INTEGER NOT NULL REFERENCES members(id),
    empty_alert_sent  INTEGER NOT NULL DEFAULT 0,
    created_at        TEXT NOT NULL
);

-- Organisers who are told about this trip (e.g. an empty place near the start).
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id     INTEGER NOT NULL REFERENCES trips(id),
    member_id   INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);

-- One row per sign-up. The id gives the order of the waiting list; signing up
-- again after dropping out makes a new row, so it goes to the back.
CREATE TABLE IF NOT EXISTS bookings (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id        INTEGER NOT NULL REFERENCES trips(id),
    member_id      INTEGER NOT NULL REFERENCES members(id),
    guest_name     TEXT,
    status         TEXT NOT NULL CHECK (status IN ('going', 'waiting', 'dropped')),
    reminder_sent  INTEGER NOT NULL DEFAULT 0,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS one_live_booking
    ON bookings (trip_id, member_id) WHERE status IN ('going', 'waiting');
CREATE INDEX IF NOT EXISTS bookings_by_trip ON bookings (trip_id, status, id);
CREATE INDEX IF NOT EXISTS trips_by_start ON trips (starts_at);
"""


def open_database(data_dir):
    conn = sqlite3.connect(os.path.join(data_dir, "club.db"), check_same_thread=False,
                           isolation_level="DEFERRED")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    conn.commit()
    return conn

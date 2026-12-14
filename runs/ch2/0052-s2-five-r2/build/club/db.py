"""The SQLite database. All times are stored as text in UTC (see clock.fmt)."""
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,      -- lower case, no spaces
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active    INTEGER NOT NULL DEFAULT 1 -- removed members are kept for trip history
);
-- Login links and sessions. Only a hash of each secret is stored.
CREATE TABLE IF NOT EXISTS tokens (
    hash      TEXT PRIMARY KEY,
    kind      TEXT NOT NULL,             -- 'login' or 'session'
    member_id INTEGER NOT NULL REFERENCES members(id),
    expires   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    description TEXT NOT NULL,
    starts_at   TEXT NOT NULL,
    places      INTEGER NOT NULL,
    cancelled   INTEGER NOT NULL DEFAULT 0,
    alerted     INTEGER NOT NULL DEFAULT 0  -- empty-place alert sent
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id   INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
-- The id gives the order of the waiting list: dropping out deletes the row, so
-- signing up again goes to the back.
CREATE TABLE IF NOT EXISTS bookings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id    INTEGER NOT NULL REFERENCES trips(id),
    member_id  INTEGER NOT NULL REFERENCES members(id),
    status     TEXT NOT NULL,              -- 'going' or 'waiting'
    guest_name TEXT,
    offered    INTEGER NOT NULL DEFAULT 0, -- was waiting when a late place came free
    reminded   INTEGER NOT NULL DEFAULT 0,
    UNIQUE (trip_id, member_id)
);
-- Mail waiting to be written out; see mail.py.
CREATE TABLE IF NOT EXISTS outbox (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL
);
"""


def connect(path: Path) -> sqlite3.Connection:
    # The connection is shared between threads; App.transaction serialises its use.
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn

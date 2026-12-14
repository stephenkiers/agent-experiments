"""The SQLite database under DATA_DIR."""
import os
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,          -- '' once erased
    email_key TEXT UNIQUE,        -- NULL once erased
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL DEFAULT 0,
    hidden INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    erased INTEGER NOT NULL DEFAULT 0);

CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at REAL NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    time_version INTEGER NOT NULL DEFAULT 0,  -- goes up when the start moves
    late_free INTEGER NOT NULL DEFAULT 0);    -- free places already announced

CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id));

-- The id gives the order of the queue: first come, first served.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    guest TEXT,                   -- NULL: no guest; '': a guest since erased
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    offer_until REAL,             -- set while one place is held for them
    lapsed INTEGER NOT NULL DEFAULT 0,  -- let an offer of the open place run out
    UNIQUE (trip_id, member_id));

CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, time_version INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id, time_version));

CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS link_requests (email_key TEXT NOT NULL, at REAL NOT NULL);

-- Mail not yet sent. Rows are deleted once they go.
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    member_id INTEGER,            -- the address is looked up when sending
    address TEXT,                 -- used only when there is no member
    trip_id INTEGER,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    created REAL NOT NULL,
    next_attempt REAL NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    failed INTEGER NOT NULL DEFAULT 0,  -- given up
    error TEXT NOT NULL DEFAULT '');

CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at REAL NOT NULL,
    action TEXT NOT NULL,
    actor_id INTEGER,             -- NULL: done by the service itself
    member_id INTEGER,
    trip_id INTEGER,
    details TEXT NOT NULL);       -- never holds personal details
"""


def connect(data_dir):
    connection = sqlite3.connect(os.path.join(data_dir, "club.db"), check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.executescript(SCHEMA)
    return connection

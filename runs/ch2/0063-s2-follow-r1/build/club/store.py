"""The SQLite database under DATA_DIR."""

import sqlite3
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL UNIQUE,          -- stored in lower case
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active    INTEGER NOT NULL DEFAULT 1     -- removed members are kept for history
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    title     TEXT NOT NULL,
    starts_at REAL NOT NULL,
    places    INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    alerted   INTEGER NOT NULL DEFAULT 0,    -- empty-place email sent
    last_free INTEGER NOT NULL DEFAULT 0     -- free places when last looked at
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
-- One booking is a member and, optionally, their guest. The id gives queue order.
CREATE TABLE IF NOT EXISTS bookings (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id     INTEGER NOT NULL,
    member_id   INTEGER NOT NULL,
    guest_name  TEXT,
    status      TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    offer_until REAL,                        -- holds one place for a waiting pair
    lapsed      INTEGER NOT NULL DEFAULT 0,  -- let such an offer run out
    told        INTEGER NOT NULL DEFAULT 0,  -- told of a free place, late on
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminded (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT, payload TEXT NOT NULL
);
"""


def connect(data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    # Shared between threads; the application's lock allows one user at a time.
    db = sqlite3.connect(data_dir / "club.sqlite3", isolation_level=None, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    except BaseException:
        db.execute("ROLLBACK")
        raise

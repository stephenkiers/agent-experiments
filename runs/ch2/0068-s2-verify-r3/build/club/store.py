"""The SQLite database, DATA_DIR/club.db."""

import sqlite3
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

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
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    description TEXT NOT NULL,
    starts_at   INTEGER NOT NULL,
    places      INTEGER NOT NULL,
    cancelled   INTEGER NOT NULL DEFAULT 0,
    alerted     INTEGER NOT NULL DEFAULT 0      -- the empty-place email goes once per trip
);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY (trip_id, member_id)
);
-- One booking is a member and, optionally, their guest. The id gives the queue order.
CREATE TABLE IF NOT EXISTS bookings (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id      INTEGER NOT NULL,
    member_id    INTEGER NOT NULL,
    status       TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name   TEXT,
    reminded_for INTEGER,                       -- start time the reminder was sent for
    UNIQUE (trip_id, member_id)
);
-- Emails waiting to be written to the outbox. Queued in the same transaction as the
-- change they describe, so neither can happen without the other.
CREATE TABLE IF NOT EXISTS mail (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL, kind TEXT NOT NULL
);
"""


@dataclass
class Context:
    """What one piece of work needs: an open transaction, the time and the settings."""

    db: sqlite3.Connection
    now: int
    config: object


class Store:
    def __init__(self, data_dir):
        data_dir = Path(data_dir)
        data_dir.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(data_dir / "club.db", check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(SCHEMA)
        self._lock = threading.RLock()

    @contextmanager
    def transaction(self):
        """One at a time, so two people can never take the same last place."""
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield self._db
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise

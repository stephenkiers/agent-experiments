"""The SQLite database and the context each operation runs in."""
import sqlite3
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from . import clock

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at INTEGER NOT NULL,
    places INTEGER NOT NULL,
    meeting_point TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    cancelled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY (trip_id, member_id)
);
-- The id gives the order of the waiting list.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    offered INTEGER NOT NULL DEFAULT 0,  -- asked to accept a place in the late window
    UNIQUE (trip_id, member_id)
);
-- Kept apart from bookings so that dropping out and rejoining does not repeat a reminder.
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    starts_at INTEGER NOT NULL,          -- a new date or time earns a new reminder
    PRIMARY KEY (trip_id, member_id)
);
-- Mail waits here until the change that caused it has been committed.
CREATE TABLE IF NOT EXISTS mail (id INTEGER PRIMARY KEY AUTOINCREMENT, message TEXT NOT NULL);
"""


@dataclass
class Context:
    """What one operation needs: the database, the settings and a single 'now'."""
    db: sqlite3.Connection
    config: object
    now: int


class Store:
    def __init__(self, data_dir: Path, config):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir = data_dir
        self.config = config
        self.lock = threading.RLock()
        self.db = sqlite3.connect(data_dir / "club.db", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    @contextmanager
    def operation(self):
        """One operation at a time, all or nothing. With about 200 members, one lock
        is plenty, and it stops two people being given the same last place."""
        with self.lock, self.db:
            yield Context(self.db, self.config, clock.now(self.data_dir))

"""The database (DATA_DIR/club.db). All reading and writing happens inside a transaction."""
import sqlite3
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime

from .clock import to_text

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,        -- lower case, no spaces: how addresses are compared
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active    INTEGER NOT NULL DEFAULT 1   -- removed members are switched off, never deleted
);

CREATE TABLE IF NOT EXISTS trips (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    title             TEXT NOT NULL,
    starts_at         TEXT NOT NULL,
    places            INTEGER NOT NULL CHECK (places >= 1),
    cancelled         INTEGER NOT NULL DEFAULT 0,
    empty_checked_for TEXT               -- starts_at for which the empty-place check has been made
);

CREATE TABLE IF NOT EXISTS contacts (
    trip_id   INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members,
    PRIMARY KEY (trip_id, member_id)
);

-- One row per member on a trip. A guest is part of the member's row and takes a second place.
CREATE TABLE IF NOT EXISTS bookings (
    trip_id      INTEGER NOT NULL REFERENCES trips,
    member_id    INTEGER NOT NULL REFERENCES members,
    status       TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    queue_number INTEGER NOT NULL,       -- lower joined first
    guest_name   TEXT,
    offered      INTEGER NOT NULL DEFAULT 0,  -- told about the place(s) free right now
    PRIMARY KEY (trip_id, member_id)
);

-- A reminder is recorded here as it is queued, so each is sent once, restarts included.
CREATE TABLE IF NOT EXISTS reminders (
    trip_id   INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members,
    trip_date TEXT NOT NULL,             -- the trip's date in club time
    PRIMARY KEY (trip_id, member_id, trip_date)
);

CREATE TABLE IF NOT EXISTS log (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    at      TEXT NOT NULL,
    by      TEXT,                        -- email address; NULL when the service did it itself
    action  TEXT NOT NULL,
    member  TEXT,
    trip_id INTEGER
);

-- Mail waiting to be sent. A row is deleted once sent.
CREATE TABLE IF NOT EXISTS mail (
    id              TEXT PRIMARY KEY,
    member_id       INTEGER REFERENCES members,  -- NULL for mail to the club_contact
    trip_id         INTEGER REFERENCES trips,
    kind            TEXT NOT NULL,
    message         TEXT NOT NULL,       -- JSON, exactly what the mail sender is given
    failed_at       TEXT,                -- first failure
    attempts        INTEGER NOT NULL DEFAULT 0,
    error           TEXT,
    next_attempt_at TEXT,
    retrying        INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
"""


@dataclass
class Tx:
    """One transaction. `now` is fixed for its duration."""

    db: sqlite3.Connection
    moment: datetime
    settings: object

    @property
    def now(self):
        return to_text(self.moment)

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)


class Store:
    """One connection behind one lock: ample for a club, and it rules out double-booked places."""

    def __init__(self, settings, clock):
        self.settings, self.clock = settings, clock
        self._lock = threading.RLock()
        self._db = sqlite3.connect(settings.data_dir / "club.db", check_same_thread=False,
                                   isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode = WAL")
        self._db.execute("PRAGMA synchronous = FULL")
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        """Everything inside happens completely or, on any exception, not at all."""
        with self._lock:
            tx = Tx(self._db, self.clock.now(), self.settings)
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield tx
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise

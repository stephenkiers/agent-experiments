"""The database (SQLite, in DATA_DIR) and the unit of work used to change it."""

import contextlib
import sqlite3
import threading

from . import clock, mail

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active    INTEGER NOT NULL DEFAULT 1      -- removed members are switched off, never deleted
);
CREATE TABLE IF NOT EXISTS trips (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    starts_at  TEXT NOT NULL,
    places     INTEGER NOT NULL,
    cancelled  INTEGER NOT NULL DEFAULT 0,
    alert_done INTEGER NOT NULL DEFAULT 0     -- the empty-place check has been made
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id   INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
-- One member, plus their guest if any. The id gives the order of the waiting list.
CREATE TABLE IF NOT EXISTS bookings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id    INTEGER NOT NULL REFERENCES trips(id),
    member_id  INTEGER NOT NULL REFERENCES members(id),
    status     TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminders (
    trip_id   INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
-- Mail is saved with the change that caused it, then written to the outbox.
CREATE TABLE IF NOT EXISTS pending_mail (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL
);
"""


class Unit:
    """Everything one request (or one timer tick) needs."""

    def __init__(self, db, config, now):
        self.db = db
        self.config = config
        self.now = now

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def send(self, to, kind, subject, body):
        mail.queue(self.db, to, kind, subject, body)


class Store:
    def __init__(self, data_dir, config):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.config = config
        self.clock = clock.Clock(data_dir)
        self.outbox = mail.Outbox(data_dir)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(
            data_dir / "club.db", timeout=10, isolation_level=None, check_same_thread=False
        )
        self._db.row_factory = sqlite3.Row
        self._db.executescript(SCHEMA)

    @contextlib.contextmanager
    def unit(self):
        """One change at a time, all or nothing. This is what stops two people
        getting the last place."""
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield Unit(self._db, self.config, self.clock.now())
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise
            self.outbox.flush(self._db)

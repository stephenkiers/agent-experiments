"""The database, and the unit of work every change is made in."""

import sqlite3
import threading
from contextlib import contextmanager

from . import clock, mail, reminders

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    email      TEXT NOT NULL,
    email_key  TEXT NOT NULL UNIQUE,      -- lower case, no spaces
    name       TEXT NOT NULL,
    phone      TEXT NOT NULL,
    organiser  INTEGER NOT NULL,
    active     INTEGER NOT NULL DEFAULT 1 -- members are switched off, never deleted
);
-- Login links and sessions.  Only a hash of each secret is kept.
CREATE TABLE IF NOT EXISTS tokens (
    hash       TEXT PRIMARY KEY,
    kind       TEXT NOT NULL,             -- 'login' or 'session'
    member_id  INTEGER NOT NULL REFERENCES members(id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    starts_at  TEXT NOT NULL,
    places     INTEGER NOT NULL,
    cancelled  INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id    INTEGER NOT NULL REFERENCES trips(id),
    member_id  INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
-- One row per member on a trip.  The waiting list is in id order.
CREATE TABLE IF NOT EXISTS bookings (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id      INTEGER NOT NULL REFERENCES trips(id),
    member_id    INTEGER NOT NULL REFERENCES members(id),
    guest_name   TEXT,
    status       TEXT NOT NULL,           -- 'going' or 'waiting'
    reminded_for TEXT,                    -- trip start the reminder was sent for
    UNIQUE (trip_id, member_id)
);
-- Emails decided on but not yet written to the outbox.
CREATE TABLE IF NOT EXISTS mail_queue (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    message    TEXT NOT NULL
);
"""


class Work:
    """What a single operation needs: the database, the settings and the time."""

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


class Store:
    def __init__(self, data_dir, config):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.config = config
        self.clock_file = data_dir / "now.txt"
        self.outbox = mail.Outbox(data_dir)
        self.lock = threading.Lock()
        self.db = sqlite3.connect(data_dir / "club.db", isolation_level=None,
                                  check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA)

    @contextmanager
    def work(self):
        """One all-or-nothing operation.  Operations run one at a time, so two
        people can never be given the same last place.

        Any reminders the operation makes due are queued with it, and emails are
        written out only once the change is safely saved.
        """
        with self.lock:
            work = Work(self.db, self.config, clock.now(self.clock_file))
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield work
                reminders.send_due(work)
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            finally:
                self.outbox.flush(self.db)

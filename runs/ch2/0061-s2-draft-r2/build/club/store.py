"""The database and the outbox.

Everything happens inside `Store.transaction()`, one at a time. Emails are
queued in the database as part of the same transaction as the change that
caused them, and written to files after it commits. So a crash cannot lose an
email or record one as sent when it was not.
"""
import json
import os
import sqlite3
import threading
from contextlib import contextmanager

from . import clock

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,     -- lower case, for matching
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1   -- removed members are kept for history
);
CREATE TABLE IF NOT EXISTS credentials (
    hash TEXT PRIMARY KEY,
    kind TEXT NOT NULL,                 -- 'link' or 'session'
    member_id INTEGER NOT NULL REFERENCES members(id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    empty_alert_sent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
-- A booking is a member plus, perhaps, a guest. Its id gives the queue order.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    status TEXT NOT NULL,               -- 'going' or 'waiting'
    guest_name TEXT,
    offered INTEGER NOT NULL DEFAULT 0, -- free places we last emailed them about
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    starts_at TEXT NOT NULL,
    PRIMARY KEY (trip_id, member_id, starts_at)
);
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL
);
"""


class Context:
    """What one operation needs: the database, the settings and the time."""

    def __init__(self, db, config, data_dir):
        self.db = db
        self.config = config
        self._data_dir = data_dir
        self._now = None

    @property
    def now(self):
        if self._now is None:  # one time for the whole operation
            self._now = clock.now(self._data_dir)
        return self._now

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)


class Store:
    def __init__(self, data_dir, config):
        self.data_dir = data_dir
        self.config = config
        self.outbox_dir = os.path.join(data_dir, "outbox")
        os.makedirs(self.outbox_dir, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(
            os.path.join(data_dir, "club.db"), check_same_thread=False, isolation_level=None
        )
        self._db.row_factory = sqlite3.Row
        self._db.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield Context(self._db, self.config, self.data_dir)
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise
            try:
                self._deliver()
            except OSError as error:  # the change stands; the timer retries
                print(f"Could not write mail, will retry: {error}", flush=True)

    def _deliver(self):
        for row in self._db.execute("SELECT id, message FROM outbox ORDER BY id").fetchall():
            # The name comes from the row, so a retry overwrites, never duplicates.
            name = f"{row['id']:08d}.json"
            partial = os.path.join(self.data_dir, name + ".partial")
            with open(partial, "w", encoding="utf-8") as file:
                json.dump(json.loads(row["message"]), file, ensure_ascii=False, indent=1)
            os.replace(partial, os.path.join(self.outbox_dir, name))
            self._db.execute("DELETE FROM outbox WHERE id = ?", (row["id"],))

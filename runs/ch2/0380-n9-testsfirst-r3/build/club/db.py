"""The SQLite store. One connection, one lock: the club is small and this keeps rules simple."""
import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
  id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL, email_key TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL, phone TEXT NOT NULL, organiser INTEGER NOT NULL,
  active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS tokens (          -- login links and sessions, stored hashed
  hash TEXT PRIMARY KEY, kind TEXT NOT NULL, member_id INTEGER NOT NULL,
  expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS link_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS trips (
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, starts_at TEXT NOT NULL,
  places INTEGER NOT NULL, cancelled INTEGER NOT NULL DEFAULT 0,
  time_version INTEGER NOT NULL DEFAULT 0,    -- goes up each time the date or time changes
  meeting_point TEXT NOT NULL DEFAULT '',
  reserve_limit INTEGER);                     -- NULL: no limit on the waiting list
CREATE TABLE IF NOT EXISTS contacts (
  trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS bookings (         -- id order is queue order
  id INTEGER PRIMARY KEY AUTOINCREMENT, trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
  status TEXT NOT NULL, guest_name TEXT, offered INTEGER NOT NULL DEFAULT 0,
  UNIQUE (trip_id, member_id));
CREATE TABLE IF NOT EXISTS reminded (
  trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, time_version INTEGER NOT NULL,
  PRIMARY KEY (trip_id, member_id, time_version));
CREATE TABLE IF NOT EXISTS log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, by TEXT, action TEXT NOT NULL,
  member TEXT, trip_id INTEGER);
CREATE TABLE IF NOT EXISTS mail (             -- waiting to be sent, or failed
  id INTEGER PRIMARY KEY AUTOINCREMENT, message TEXT NOT NULL, kind TEXT NOT NULL,
  trip_id INTEGER, member_id INTEGER, attempts INTEGER NOT NULL DEFAULT 0,
  first_failed_at TEXT, last_tried_at TEXT, next_try_at TEXT, error TEXT,
  retrying INTEGER NOT NULL DEFAULT 1);
"""


class Database:
    def __init__(self, data_dir):
        self.lock = threading.RLock()
        self.connection = sqlite3.connect(os.path.join(data_dir, "club.db"),
                                          check_same_thread=False, isolation_level=None)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)
        self._upgrade()

    def _upgrade(self):
        """Add columns that a database made by an earlier version does not have."""
        columns = [c["name"] for c in self.all("PRAGMA table_info(trips)")]
        if "reserve_limit" not in columns:
            self.run("ALTER TABLE trips ADD COLUMN reserve_limit INTEGER")
        if "meeting_point" not in columns:
            self.run("ALTER TABLE trips ADD COLUMN meeting_point TEXT NOT NULL DEFAULT ''")

    @contextmanager
    def transaction(self):
        """Everything inside happens completely or not at all, including queued mail."""
        with self.lock:
            self.connection.execute("BEGIN IMMEDIATE")
            try:
                yield
            except BaseException:
                self.connection.execute("ROLLBACK")
                raise
            self.connection.execute("COMMIT")

    def run(self, sql, *values):
        return self.connection.execute(sql, values)

    def all(self, sql, *values):
        return self.run(sql, *values).fetchall()

    def one(self, sql, *values):
        rows = self.all(sql, *values)
        return rows[0] if rows else None

    def close(self):
        with self.lock:
            self.connection.close()

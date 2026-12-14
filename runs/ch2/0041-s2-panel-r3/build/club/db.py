"""SQLite storage. All access goes through Database.transaction()."""
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
  id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL, email_key TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL, phone TEXT NOT NULL, organiser INTEGER NOT NULL,
  active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS trips (
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, starts_at REAL NOT NULL,
  places INTEGER NOT NULL, description TEXT NOT NULL DEFAULT '',
  meeting_point TEXT NOT NULL DEFAULT '', cancelled INTEGER NOT NULL DEFAULT 0,
  cancel_reason TEXT NOT NULL DEFAULT '',
  time_version INTEGER NOT NULL DEFAULT 1);  -- goes up when starts_at changes
CREATE TABLE IF NOT EXISTS contacts (
  trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS bookings (
  trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
  status TEXT NOT NULL,               -- going, waiting or dropped
  guests TEXT NOT NULL DEFAULT '[]',  -- JSON list of guest names
  queue_seq INTEGER NOT NULL,         -- order of joining: first come, first served
  PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS reminders (
  trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, time_version INTEGER NOT NULL,
  PRIMARY KEY (trip_id, member_id, time_version));
CREATE TABLE IF NOT EXISTS login_tokens (
  hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
  hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS mail (
  id INTEGER PRIMARY KEY AUTOINCREMENT, recipient TEXT NOT NULL, subject TEXT NOT NULL,
  body TEXT NOT NULL, kind TEXT NOT NULL, reply_to TEXT NOT NULL,
  trip_id INTEGER, member_id INTEGER,
  status TEXT NOT NULL DEFAULT 'pending',  -- pending, sent, failed or cancelled
  attempts INTEGER NOT NULL DEFAULT 0, next_attempt REAL NOT NULL DEFAULT 0,
  created_at REAL NOT NULL, error TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS mail_due ON mail (status, next_attempt);
CREATE TABLE IF NOT EXISTS log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL, actor_id INTEGER,
  action TEXT NOT NULL, trip_id INTEGER, member_id INTEGER, details TEXT NOT NULL);
"""


class Database:
    """One connection guarded by one lock: plenty for a club, and free of races."""

    def __init__(self, path):
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._lock = threading.RLock()

    @contextmanager
    def transaction(self):
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise
            self._conn.execute("COMMIT")

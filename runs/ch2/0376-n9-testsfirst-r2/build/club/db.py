"""SQLite storage. One connection and one lock: every change is a single transaction."""
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
  id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT, email_key TEXT UNIQUE, name TEXT NOT NULL,
  phone TEXT NOT NULL DEFAULT '', organiser INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1, hidden INTEGER NOT NULL DEFAULT 0,
  erased INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS login_tokens (hash TEXT PRIMARY KEY, member_id INTEGER, expires INTEGER);
CREATE TABLE IF NOT EXISTS sessions (hash TEXT PRIMARY KEY, member_id INTEGER, expires INTEGER);
CREATE TABLE IF NOT EXISTS link_requests (email_key TEXT, at INTEGER);
CREATE TABLE IF NOT EXISTS trips (
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, starts_at INTEGER, places INTEGER,
  meeting_point TEXT, description TEXT, cancelled INTEGER NOT NULL DEFAULT 0, cancel_reason TEXT,
  offer_since INTEGER,             -- when the current round of late offers began
  offer_alerted INTEGER NOT NULL DEFAULT 0,
  reserve_limit INTEGER);          -- longest waiting list; NULL for no limit
CREATE TABLE IF NOT EXISTS contacts (trip_id INTEGER, member_id INTEGER, PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS bookings (
  id INTEGER PRIMARY KEY AUTOINCREMENT,   -- also the order of the waiting list
  trip_id INTEGER, member_id INTEGER, status TEXT, guest_name TEXT,
  told INTEGER NOT NULL DEFAULT 0,        -- emailed about a late free place
  could INTEGER NOT NULL DEFAULT 0,       -- ... and there was room for them to take it
  UNIQUE (trip_id, member_id));
CREATE TABLE IF NOT EXISTS reminders (trip_id INTEGER, member_id INTEGER, PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER, by_id INTEGER, action TEXT,
  member_id INTEGER, trip_id INTEGER);
CREATE TABLE IF NOT EXISTS mail (          -- waiting to be sent, or failed
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, recipient TEXT, subject TEXT, body TEXT,
  reply_to TEXT, member_id INTEGER, about_id INTEGER, trip_id INTEGER, starts_at INTEGER,
  attempts INTEGER NOT NULL DEFAULT 0, first_failed_at INTEGER, next_try INTEGER NOT NULL DEFAULT 0,
  last_error TEXT, retrying INTEGER NOT NULL DEFAULT 1);
"""


class Database:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        # Databases made before a column existed gain it here.
        if "reserve_limit" not in [c["name"] for c in self.conn.execute("PRAGMA table_info(trips)")]:
            self.conn.execute("ALTER TABLE trips ADD COLUMN reserve_limit INTEGER")

    @contextmanager
    def transaction(self):
        with self.lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield self.conn
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise
            self.conn.execute("COMMIT")

    def close(self):
        with self.lock:
            self.conn.close()

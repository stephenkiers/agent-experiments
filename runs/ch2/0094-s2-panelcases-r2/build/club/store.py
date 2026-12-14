"""SQLite storage.  All access goes through one locked transaction at a time."""
import contextlib
import os
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL, email_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL, phone TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL, details TEXT NOT NULL DEFAULT '',
    starts_at REAL NOT NULL, places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    version INTEGER NOT NULL DEFAULT 1,          -- goes up when the trip is moved
    announced_free INTEGER NOT NULL DEFAULT 0);  -- late free places already emailed
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS bookings (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    seq INTEGER NOT NULL,                  -- order of joining
    offer_until REAL,                      -- set while a single place is held for them
    passed INTEGER NOT NULL DEFAULT 0,     -- let the offer of the current free place go
    PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, version INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id, version));
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL,
    actor_id INTEGER, action TEXT NOT NULL,
    trip_id INTEGER, member_id INTEGER, detail TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ref TEXT NOT NULL,
    member_id INTEGER NOT NULL, trip_id INTEGER, version INTEGER,
    kind TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',   -- pending, sent, abandoned, dropped
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt REAL NOT NULL, first_failed REAL, last_error TEXT,
    expires_at REAL);
CREATE INDEX IF NOT EXISTS mail_pending ON mail (status, next_attempt);
"""


class Store:
    def __init__(self, data_dir):
        self._lock = threading.RLock()
        self._con = sqlite3.connect(os.path.join(data_dir, "club.db"),
                                    check_same_thread=False, isolation_level=None)
        self._con.row_factory = sqlite3.Row
        self._con.executescript(SCHEMA)

    @contextlib.contextmanager
    def transaction(self):
        with self._lock:
            self._con.execute("BEGIN IMMEDIATE")
            try:
                yield self._con
            except BaseException:
                self._con.execute("ROLLBACK")
                raise
            self._con.execute("COMMIT")


class Op:
    """One transaction's view of the world: the database, the time and the settings."""

    def __init__(self, con, config, now):
        self.con, self.config, self.now = con, config, now

    def run(self, sql, *args):
        return self.con.execute(sql, args)

    def one(self, sql, *args):
        return self.run(sql, *args).fetchone()

    def all(self, sql, *args):
        return self.run(sql, *args).fetchall()

    def log(self, actor_id, action, trip_id=None, member_id=None, detail=""):
        """Record who did what.  actor_id None means the service did it itself."""
        self.run("INSERT INTO log (at, actor_id, action, trip_id, member_id, detail)"
                 " VALUES (?,?,?,?,?,?)",
                 self.now, actor_id, action, trip_id, member_id, detail)

"""SQLite storage. One connection, used by one thread at a time."""
import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT, email_key TEXT UNIQUE,
    phone TEXT NOT NULL, organiser INTEGER NOT NULL, active INTEGER NOT NULL,
    erased INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, starts_at TEXT NOT NULL,
    places INTEGER NOT NULL, cancelled INTEGER NOT NULL DEFAULT 0,
    time_version INTEGER NOT NULL DEFAULT 1, place_freed INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY (trip_id, member_id));
-- One row per member on a trip. seq is the order of joining.
CREATE TABLE IF NOT EXISTS bookings (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('going', 'waiting')),
    guest_name TEXT, seq INTEGER NOT NULL, PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, time_version INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id, time_version));
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY, at TEXT NOT NULL, actor_id INTEGER, action TEXT NOT NULL,
    trip_id INTEGER, member_id INTEGER);
-- Mail not yet sent. Rows are deleted once the mail has gone.
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY, uid TEXT NOT NULL, to_addr TEXT NOT NULL, subject TEXT NOT NULL,
    body TEXT NOT NULL, kind TEXT NOT NULL, reply_to TEXT, member_id INTEGER, trip_id INTEGER,
    time_version INTEGER, created_at TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT, next_attempt TEXT NOT NULL, gave_up INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
"""


class Database:
    def __init__(self, data_dir):
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(os.path.join(data_dir, "club.db"),
                                    check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=FULL")  # a confirmed sign-up survives a crash
        self.conn.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        """All or nothing, and nobody else reads or writes in the meantime."""
        with self.lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield self
                self.conn.execute("COMMIT")
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise

    def all(self, sql, *args):
        return self.conn.execute(sql, args).fetchall()

    def one(self, sql, *args):
        return self.conn.execute(sql, args).fetchone()

    def run(self, sql, *args):
        return self.conn.execute(sql, args).lastrowid

    def insert(self, table, **values):
        columns = ", ".join(values)
        marks = ", ".join("?" * len(values))
        return self.run(f"INSERT INTO {table} ({columns}) VALUES ({marks})", *values.values())

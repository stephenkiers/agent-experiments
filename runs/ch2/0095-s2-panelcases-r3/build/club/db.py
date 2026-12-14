"""SQLite storage. One connection, shared by all threads and guarded by one lock."""
import contextlib
import os
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT, email_key TEXT UNIQUE,           -- both NULL once erased
    name TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,           -- 0 means switched off
    erased INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS login_tokens (hash TEXT PRIMARY KEY, member_id INTEGER, expires_at TEXT);
CREATE TABLE IF NOT EXISTS sessions (hash TEXT PRIMARY KEY, member_id INTEGER, expires_at TEXT);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL, starts_at TEXT NOT NULL, places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    time_version INTEGER NOT NULL DEFAULT 0,     -- goes up when the start time changes
    announced INTEGER NOT NULL DEFAULT 0,        -- free places last emailed in the late window
    hold_member INTEGER, hold_until TEXT);       -- a lone free place held for a member with a guest
CREATE TABLE IF NOT EXISTS contacts (trip_id INTEGER, member_id INTEGER, PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,        -- also the order of the waiting list
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    lapsed INTEGER NOT NULL DEFAULT 0,           -- let a held place go by
    offer_floor INTEGER NOT NULL DEFAULT 0,      -- last mail id before they joined
    UNIQUE (trip_id, member_id));
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL, file_name TEXT NOT NULL,
    kind TEXT NOT NULL, topic TEXT NOT NULL,
    to_member INTEGER, to_address TEXT,          -- one of the two
    about_member INTEGER, trip_id INTEGER, time_version INTEGER,
    subject TEXT NOT NULL, body TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'pending',       -- pending, sent, failed, discarded
    attempts INTEGER NOT NULL DEFAULT 0, error TEXT);
CREATE INDEX IF NOT EXISTS mail_state ON mail (state);
CREATE INDEX IF NOT EXISTS mail_about ON mail (trip_id, about_member, kind);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL, by_member INTEGER NOT NULL, member_id INTEGER,
    action TEXT NOT NULL, trip_id INTEGER, details TEXT NOT NULL);
"""


class Database:
    def __init__(self, data_dir):
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(
            os.path.join(data_dir, "club.sqlite3"), check_same_thread=False, isolation_level=None
        )
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA secure_delete = ON")  # erased details really go
        self.conn.executescript(SCHEMA)

    @contextlib.contextmanager
    def transaction(self):
        with self.lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield self
                self.conn.execute("COMMIT")
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise

    def run(self, sql, *args):
        with self.lock:
            return self.conn.execute(sql, args)

    def all(self, sql, *args):
        with self.lock:
            return self.conn.execute(sql, args).fetchall()

    def one(self, sql, *args):
        with self.lock:
            return self.conn.execute(sql, args).fetchone()

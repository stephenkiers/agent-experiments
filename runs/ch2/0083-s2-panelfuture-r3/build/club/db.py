"""SQLite storage. One connection and one lock: a club is small, correctness matters."""
import contextlib
import os
import secrets
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT, email_key TEXT UNIQUE,      -- both NULL once erased
    name TEXT NOT NULL, phone TEXT NOT NULL,
    organiser INTEGER NOT NULL, active INTEGER NOT NULL, erased INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL, starts_at TEXT NOT NULL, places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,   -- also the order of the waiting list
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guests TEXT NOT NULL,                   -- JSON list of names
    UNIQUE (trip_id, member_id));
CREATE TABLE IF NOT EXISTS reminders (      -- who has been reminded of a trip's current date
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, sent_at TEXT NOT NULL,
    PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL, actor_id INTEGER, action TEXT NOT NULL,
    trip_id INTEGER, member_id INTEGER, details TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS mail (           -- unsent mail only; rows go once sent
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL, recipient TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL,
    reply_to TEXT NOT NULL, trip_id INTEGER, member_id INTEGER, about_id INTEGER,
    created_at TEXT NOT NULL, next_attempt_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0, last_error TEXT, gave_up INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS login_requests (address TEXT NOT NULL, at TEXT NOT NULL);
"""


class Database:
    def __init__(self, data_dir):
        path = os.path.join(data_dir, "club.sqlite3")
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA secure_delete = ON")  # erased details really go
        self.conn.executescript(SCHEMA)
        self.lock = threading.RLock()

    @contextlib.contextmanager
    def transaction(self):
        """Everything inside happens completely or not at all."""
        with self.lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield
                self.conn.execute("COMMIT")
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise

    def run(self, sql, *args):
        return self.conn.execute(sql, args)

    def all(self, sql, *args):
        return self.conn.execute(sql, args).fetchall()

    def one(self, sql, *args):
        return self.conn.execute(sql, args).fetchone()

    def insert(self, table, **values):
        columns = ", ".join(values)
        marks = ", ".join("?" * len(values))
        sql = f"INSERT INTO {table} ({columns}) VALUES ({marks})"
        return self.conn.execute(sql, tuple(values.values())).lastrowid

    def initialised(self):
        return self.one("SELECT 1 FROM meta WHERE key = 'instance'") is not None

    def mark_initialised(self):
        self.insert("meta", key="instance", value=secrets.token_hex(4))

    def instance(self):
        return self.one("SELECT value FROM meta WHERE key = 'instance'")["value"]

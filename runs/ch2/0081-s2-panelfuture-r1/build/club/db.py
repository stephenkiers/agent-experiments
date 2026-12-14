"""The database. One connection, one change at a time.

Every read and write happens inside `transaction()`, which takes a lock, so two people asking for
the last place are dealt with one after the other. A change is on disk before we reply.
"""
import json
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL, email_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL, phone TEXT NOT NULL, organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, starts_at TEXT NOT NULL,
    places INTEGER NOT NULL, cancelled INTEGER NOT NULL DEFAULT 0,
    time_version INTEGER NOT NULL DEFAULT 0,   -- goes up each time the trip is moved
    offered INTEGER NOT NULL DEFAULT 0);       -- free places the waiting list has been told about
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS bookings (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,     -- the waiting list is in this order
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('going', 'waiting')),
    guests TEXT NOT NULL,                      -- JSON list of names
    UNIQUE (trip_id, member_id));
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, time_version INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id, time_version));
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL,
    actor_id INTEGER,                          -- empty when the service did it by itself
    action TEXT NOT NULL, trip_id INTEGER, member_id INTEGER, details TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT NOT NULL, kind TEXT NOT NULL,
    member_id INTEGER, recipient TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL,
    reply_to TEXT NOT NULL, guard TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT,
    status TEXT NOT NULL DEFAULT 'pending',    -- pending, sent, failed or discarded
    attempts INTEGER NOT NULL DEFAULT 0, first_failed_at TEXT, next_attempt_at TEXT, error TEXT);
CREATE TABLE IF NOT EXISTS login_links (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS mail_status ON mail (status);
"""


class Database:
    def __init__(self, path):
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=FULL")
        self._conn.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
                self._conn.execute("COMMIT")
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise


def insert(conn, table, **values):
    columns = ", ".join(values)
    marks = ", ".join("?" * len(values))
    cursor = conn.execute(f"INSERT INTO {table} ({columns}) VALUES ({marks})", list(values.values()))
    return cursor.lastrowid


def update(conn, table, row_id, **values):
    changes = ", ".join(f"{column} = ?" for column in values)
    conn.execute(f"UPDATE {table} SET {changes} WHERE id = ?", [*values.values(), row_id])


def log(tx, actor_id, action, trip_id=None, member_id=None, **details):
    insert(tx.conn, "log", at=tx.now_text, actor_id=actor_id, action=action, trip_id=trip_id,
           member_id=member_id, details=json.dumps(details))

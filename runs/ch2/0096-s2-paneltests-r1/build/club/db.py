"""SQLite storage. One connection, one lock: the club is small and this keeps it simple."""

import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL, email_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL, phone TEXT NOT NULL,
    organiser INTEGER NOT NULL, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL, description TEXT NOT NULL, starts_at INTEGER NOT NULL,
    places INTEGER NOT NULL, cancelled INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY (trip_id, member_id));
-- id order is the order people joined, which is the order of the waiting list.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    hold_until INTEGER,                 -- a place is being held for this pair until then
    passed INTEGER NOT NULL DEFAULT 0,  -- let a held place lapse
    told INTEGER NOT NULL DEFAULT 0,    -- has been offered a place that is still free
    late_told INTEGER NOT NULL DEFAULT 0,  -- ... in the last hours before the trip
    UNIQUE (trip_id, member_id));
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, starts_at INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id));
-- Mail waiting to be sent. A row is deleted once its email has gone.
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL, member_id INTEGER, address TEXT NOT NULL,
    trip_id INTEGER, trip_starts_at INTEGER, token_hash TEXT,
    subject TEXT NOT NULL, body TEXT NOT NULL, reply_to TEXT NOT NULL,
    queued_at INTEGER NOT NULL, tried_at INTEGER, attempts INTEGER NOT NULL DEFAULT 0,
    error TEXT, gave_up INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL, actor_id INTEGER,
    action TEXT NOT NULL, member_id INTEGER, trip_id INTEGER, detail TEXT NOT NULL);
"""


class Database:
    def __init__(self, data_dir):
        self.lock = threading.RLock()
        self.connection = sqlite3.connect(os.path.join(data_dir, "club.sqlite3"),
                                          isolation_level=None, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA synchronous=FULL")
        self.connection.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        with self.lock:
            self.connection.execute("BEGIN IMMEDIATE")
            try:
                yield self
            except BaseException:
                self.connection.execute("ROLLBACK")
                raise
            self.connection.execute("COMMIT")

    def run(self, sql, *values):
        return self.connection.execute(sql, values)

    def all(self, sql, *values):
        return self.run(sql, *values).fetchall()

    def one(self, sql, *values):
        return self.run(sql, *values).fetchone()

    def close(self):
        with self.lock:
            self.connection.close()

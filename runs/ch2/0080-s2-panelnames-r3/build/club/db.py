"""SQLite storage. One connection, shared by all threads and guarded by one lock."""
import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL, email_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL, phone TEXT NOT NULL DEFAULT '', organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS login_tokens (hash TEXT PRIMARY KEY, member_id INTEGER, expires_at INTEGER);
CREATE TABLE IF NOT EXISTS sessions (hash TEXT PRIMARY KEY, member_id INTEGER, expires_at INTEGER);
CREATE TABLE IF NOT EXISTS link_requests (email_key TEXT, at INTEGER);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, starts_at INTEGER NOT NULL,
    places INTEGER NOT NULL, cancelled INTEGER NOT NULL DEFAULT 0,
    announced INTEGER NOT NULL DEFAULT 0);  -- free places the waiting list has been told about
CREATE TABLE IF NOT EXISTS contacts (trip_id INTEGER, member_id INTEGER, PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS signups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,  -- also the order of the waiting list
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT, offered INTEGER NOT NULL DEFAULT 0, UNIQUE (trip_id, member_id));
CREATE TABLE IF NOT EXISTS reminders (trip_id INTEGER, member_id INTEGER, PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT, file_key TEXT NOT NULL,
    recipient TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL, kind TEXT NOT NULL,
    reply_to TEXT NOT NULL, member_id INTEGER, trip_id INTEGER, trip_starts_at INTEGER,
    status TEXT NOT NULL DEFAULT 'queued',  -- queued, retrying, sent, failed, dropped
    attempts INTEGER NOT NULL DEFAULT 0, first_failed_at INTEGER, last_tried_at INTEGER,
    next_try_at INTEGER, error TEXT);
CREATE INDEX IF NOT EXISTS mail_status ON mail (status);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER, actor TEXT, action TEXT,
    member TEXT, trip_id INTEGER);
"""


class Database:
    def __init__(self, data_dir):
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(os.path.join(data_dir, "club.db"), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        """Hold the lock; commit everything done inside, or nothing if it raises."""
        with self.lock, self.conn:
            yield self

    def run(self, sql, *args):
        return self.conn.execute(sql, args)

    def one(self, sql, *args):
        return self.conn.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.conn.execute(sql, args).fetchall()

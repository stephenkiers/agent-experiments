"""SQLite storage. Every change happens inside one transaction, under one lock,
so two requests can never both take the last place and a confirmed change
survives the server being killed."""

import os
import secrets
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,       -- lower case, no spaces
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1     -- removed members are switched off
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at INTEGER NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    alerted_for INTEGER,                  -- start time the empty-place alert was sent for
    meeting_point TEXT NOT NULL DEFAULT '',
    reserve_limit INTEGER                 -- most bookings allowed waiting; NULL means no limit
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT, -- also the waiting order
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    guests TEXT NOT NULL DEFAULT '[]',    -- JSON list of names
    going INTEGER NOT NULL DEFAULT 0,     -- 0 means waiting
    offer TEXT CHECK (offer IN ('held', 'open')),
    offer_expires INTEGER,                -- held offers only
    lapsed INTEGER NOT NULL DEFAULT 0,    -- let a held offer run out
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    starts_at INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id, starts_at)
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at INTEGER NOT NULL,
    by TEXT NOT NULL,
    action TEXT NOT NULL,
    member TEXT,
    trip_id INTEGER
);
CREATE TABLE IF NOT EXISTS mail (         -- waiting to be sent, or failed
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at INTEGER NOT NULL,
    kind TEXT NOT NULL,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    reply_to TEXT NOT NULL,               -- JSON list of addresses
    error TEXT                            -- set once sending has failed
);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS tokens (
    hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members(id),
    kind TEXT NOT NULL CHECK (kind IN ('login', 'session')),
    expires INTEGER NOT NULL
);
"""


class Store:
    def __init__(self, data_dir):
        os.makedirs(data_dir, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(
            os.path.join(data_dir, "club.db"), check_same_thread=False, isolation_level=None
        )
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)
        # Databases made before meeting points existed get the column added.
        if "meeting_point" not in [r["name"] for r in self.db.execute("PRAGMA table_info(trips)")]:
            self.db.execute("ALTER TABLE trips ADD COLUMN meeting_point TEXT NOT NULL DEFAULT ''")
        if "reserve_limit" not in [r["name"] for r in self.db.execute("PRAGMA table_info(trips)")]:
            self.db.execute("ALTER TABLE trips ADD COLUMN reserve_limit INTEGER")
        self.db.execute(
            "INSERT OR IGNORE INTO meta VALUES ('instance', ?)", (secrets.token_hex(4),)
        )

    @contextmanager
    def transaction(self):
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise

    def all(self, sql, *args):
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def one(self, sql, *args):
        rows = self.all(sql, *args)
        return rows[0] if rows else None

    def run(self, sql, *args):
        """Run a change and return the id of an inserted row."""
        with self.lock:
            return self.db.execute(sql, args).lastrowid

    def meta(self, key):
        row = self.one("SELECT value FROM meta WHERE key = ?", key)
        return row["value"] if row else None

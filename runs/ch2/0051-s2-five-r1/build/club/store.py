"""The database, and the context every operation works in.

All changes happen inside `Store.transaction()`, one at a time. Emails are queued
in the same transaction as the change that causes them and written to the outbox
only after it commits, so a failed request sends nothing and a crash loses nothing.
"""

import json
import os
import sqlite3
import threading
import traceback
from contextlib import contextmanager
from datetime import datetime

from .config import Clock, Config, format_time, load_config
from .errors import Refused

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL,            -- where mail is sent
    email_key TEXT NOT NULL UNIQUE,     -- the address without case or spaces
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active    INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members(id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members(id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    title            TEXT NOT NULL,
    description      TEXT NOT NULL DEFAULT '',
    starts_at        TEXT NOT NULL,
    places           INTEGER NOT NULL,
    cancelled        INTEGER NOT NULL DEFAULT 0,
    empty_alert_sent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id   INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS bookings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,   -- also the queue order
    trip_id    INTEGER NOT NULL REFERENCES trips(id),
    member_id  INTEGER NOT NULL REFERENCES members(id),
    status     TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    offered    INTEGER NOT NULL DEFAULT 0,          -- may accept a freed place
    reminded   INTEGER NOT NULL DEFAULT 0,
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS emails (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject   TEXT NOT NULL,
    body      TEXT NOT NULL,
    kind      TEXT NOT NULL
);
"""


class Context:
    """One transaction: the database, the time it happens at, and the settings."""

    def __init__(self, db, now, config):
        self.db = db
        self.now = now
        self.config = config

    @property
    def now_text(self):
        return format_time(self.now)

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def member(self, member_id):
        """An active member, or a 404."""
        row = None
        if type(member_id) is int and 0 < member_id < 2**63:
            row = self.one("SELECT * FROM members WHERE id = ? AND active = 1", member_id)
        if row is None:
            raise Refused(404, "There is no such member")
        return row


class Store:
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.outbox = os.path.join(data_dir, "outbox")
        os.makedirs(self.outbox, exist_ok=True)
        self.config: Config = load_config(data_dir)
        self.clock = Clock(data_dir)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(
            os.path.join(data_dir, "club.db"),
            check_same_thread=False,
            isolation_level=None,
            timeout=10,
        )
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        with self._lock:
            now: datetime = self.clock.now()
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield Context(self._db, now, self.config)
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise
            try:
                self.flush_outbox()
            except (OSError, sqlite3.Error):
                # The change is saved and the email is still queued: try again later.
                traceback.print_exc()

    def flush_outbox(self):
        """Write queued emails as files. Safe to repeat: each email has one file name."""
        with self._lock:
            for row in self._db.execute("SELECT * FROM emails ORDER BY id").fetchall():
                name = f"{row['id']:08d}-{row['kind']}.json"
                partial = os.path.join(self.data_dir, f"{name}.{os.getpid()}.partial")
                with open(partial, "w", encoding="utf-8") as handle:
                    json.dump(
                        {
                            "to": row["recipient"],
                            "subject": row["subject"],
                            "body": row["body"],
                            "kind": row["kind"],
                        },
                        handle,
                        ensure_ascii=False,
                        indent=2,
                    )
                os.replace(partial, os.path.join(self.outbox, name))
                self._db.execute("DELETE FROM emails WHERE id = ?", (row["id"],))

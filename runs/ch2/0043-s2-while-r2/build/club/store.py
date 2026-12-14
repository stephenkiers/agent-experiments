"""SQLite storage and the mail outbox.

Every piece of work runs in one transaction under one lock, which is plenty for a
club of a few hundred and rules out two people getting the last place. Mail is
queued in the same transaction and written to DATA_DIR/outbox/ after it commits,
so nothing is sent for a change that failed, or lost if the server stops.
"""

import json
import logging
import os
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path

from .settings import Clock, ConfigFile

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS login_tokens (
    digest TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members,
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    digest TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members,
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at INTEGER NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);
-- One row per member per trip. Dropping out deletes it. The id gives queue order.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    reminded_for INTEGER,  -- the start time they were last reminded about
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS unsent_mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    message TEXT NOT NULL
);
"""


class Transaction:
    """What one piece of work needs: the database, the time and the settings."""

    def __init__(self, db, now, config):
        self.db = db
        self.now = now
        self.config = config

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def send(self, to, subject, body, kind):
        message = {"to": to, "subject": subject, "body": body, "kind": kind}
        self.run(
            "INSERT INTO unsent_mail (filename, message) VALUES (?, ?)",
            f"{uuid.uuid4().hex}.json",
            json.dumps(message),
        )


class Store:
    def __init__(self, data_dir):
        data_dir = Path(data_dir)
        self.outbox = data_dir / "outbox"
        self.outbox.mkdir(parents=True, exist_ok=True)
        self.clock = Clock(data_dir / "now.txt")
        self.config_file = ConfigFile(data_dir / "config.json")
        self.lock = threading.Lock()
        self.db = sqlite3.connect(
            data_dir / "club.db", check_same_thread=False, isolation_level=None
        )
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield Transaction(self.db, self.clock.now(), self.config_file.read())
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self._deliver()

    def _deliver(self):
        """Write queued mail to the outbox. Anything that fails is retried next time."""
        try:
            for row in self.db.execute("SELECT * FROM unsent_mail ORDER BY id").fetchall():
                target = self.outbox / row["filename"]
                partial = target.with_suffix(".partial")
                partial.write_text(row["message"], encoding="utf-8")
                os.replace(partial, target)
                self.db.execute("DELETE FROM unsent_mail WHERE id = ?", (row["id"],))
        except (OSError, sqlite3.Error):
            log.exception("Could not write mail to the outbox; will retry")

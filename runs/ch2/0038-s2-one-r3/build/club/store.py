"""SQLite storage. Every piece of work runs inside one transaction.

Outgoing mail is queued in the database as part of that transaction and only
written to DATA_DIR/outbox/ once it has committed, so a refused or failed
request never sends anything, and a crash never loses a message.
"""

import json
import sqlite3
import threading
from contextlib import contextmanager

from . import clock

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1     -- removed members are kept for history
);
CREATE TABLE IF NOT EXISTS credentials (  -- login-link tokens and sessions
    secret TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    member_id INTEGER NOT NULL REFERENCES members,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    empty_alert_sent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS bookings (     -- a member, plus their guest if any
    id INTEGER PRIMARY KEY AUTOINCREMENT, -- also the waiting-list order
    trip_id INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members,
    guest_name TEXT,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    offered INTEGER NOT NULL DEFAULT 0,   -- told that they can accept a place
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminders (    -- who has had a trip's reminder
    trip_id INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL
);
"""


class Work:
    """What the club rules need: the database, the time, settings and mail."""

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

    def send(self, to, kind, subject, body):
        message = {"to": to, "subject": subject, "body": body, "kind": kind}
        self.run("INSERT INTO outbox (message) VALUES (?)", json.dumps(message))


class Store:
    def __init__(self, data_dir, config):
        self.data_dir = data_dir
        self.config = config
        self.outbox = data_dir / "outbox"
        self.outbox.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.db = sqlite3.connect(data_dir / "club.db", isolation_level=None,
                                  check_same_thread=False, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    @contextmanager
    def work(self):
        with self.lock:
            now = clock.now(self.data_dir)
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield Work(self.db, now, self.config)
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self._flush()

    def _flush(self):
        for row in self.db.execute("SELECT id, message FROM outbox ORDER BY id").fetchall():
            target = self.outbox / f"{row['id']:08d}.json"
            temporary = target.with_suffix(".tmp")
            temporary.write_text(row["message"], encoding="utf-8")
            temporary.replace(target)  # readers never see half a file
            self.db.execute("DELETE FROM outbox WHERE id = ?", (row["id"],))

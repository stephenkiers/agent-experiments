"""SQLite storage and the mail outbox.

Every piece of work runs inside `Store.transaction()`, one at a time, so two people can
never take the same place. Emails are queued in the same transaction as the change they
describe and written to DATA_DIR/outbox/ after it commits, so there is never one without
the other.
"""
import json
import os
import sqlite3
import threading
from contextlib import contextmanager

from . import clock

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL UNIQUE,
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active    INTEGER NOT NULL DEFAULT 1
);
-- Login links and sessions. Only a hash of each secret is kept.
CREATE TABLE IF NOT EXISTS tokens (
    hash       TEXT PRIMARY KEY,
    kind       TEXT NOT NULL,            -- 'login' or 'session'
    member_id  INTEGER NOT NULL REFERENCES members,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT NOT NULL,
    starts_at     TEXT NOT NULL,
    places        INTEGER NOT NULL,
    cancelled     INTEGER NOT NULL DEFAULT 0,
    empty_alerted INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id   INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members,
    PRIMARY KEY (trip_id, member_id)
);
-- One member, plus their guest if any. The id gives the order in the queue.
CREATE TABLE IF NOT EXISTS bookings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id    INTEGER NOT NULL REFERENCES trips,
    member_id  INTEGER NOT NULL REFERENCES members,
    status     TEXT NOT NULL,            -- 'going' or 'waiting'
    guest_name TEXT,
    UNIQUE (trip_id, member_id)
);
-- Kept apart from bookings so that dropping out and rejoining does not repeat a reminder.
CREATE TABLE IF NOT EXISTS reminders (
    trip_id   INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS outbox (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL
);
"""


class Tx:
    """What the club's rules work with: the database, the time, the settings and mail."""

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
        self.run("INSERT INTO outbox (message) VALUES (?)", json.dumps(message))


class Store:
    def __init__(self, data_dir, config):
        self.data_dir = data_dir
        self.outbox = data_dir / "outbox"
        self.outbox.mkdir(parents=True, exist_ok=True)
        self.config = config
        self.clock = clock.Clock(data_dir)
        self.lock = threading.Lock()
        db = self._connect()
        try:
            db.executescript(SCHEMA)
        finally:
            db.close()

    def _connect(self):
        db = sqlite3.connect(self.data_dir / "club.db", timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        return db

    @contextmanager
    def transaction(self):
        with self.lock:
            db = self._connect()
            try:
                db.execute("BEGIN IMMEDIATE")
                try:
                    yield Tx(db, self.clock.now(), self.config)
                except BaseException:
                    db.execute("ROLLBACK")
                    raise
                db.execute("COMMIT")
            finally:
                db.close()

    def deliver_mail(self):
        """Write queued emails to the outbox folder. Anything that fails is retried later."""
        with self.lock:
            db = self._connect()
            try:
                for row in db.execute("SELECT id, message FROM outbox ORDER BY id").fetchall():
                    partial = self.data_dir / "mail.tmp"
                    partial.write_text(row["message"], encoding="utf-8")
                    os.replace(partial, self.outbox / f"{row['id']:08d}.json")
                    db.execute("DELETE FROM outbox WHERE id = ?", (row["id"],))
            finally:
                db.close()

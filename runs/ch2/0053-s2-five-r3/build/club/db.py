"""SQLite storage and the mail outbox.

All work happens inside `Database.transaction()`, one at a time, so two people
can never take the same place. Mail is queued in the same transaction as the
change it reports, and written to DATA_DIR/outbox/ once that has committed.
"""

import json
import logging
import os
import sqlite3
import threading
from contextlib import contextmanager

from . import clock

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL,
    email_key TEXT NOT NULL,
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active    INTEGER NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_member_per_email
    ON members (email_key) WHERE active;

CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trips (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    starts_at   TEXT NOT NULL,
    places      INTEGER NOT NULL,
    cancelled   INTEGER NOT NULL DEFAULT 0,
    alerted_for TEXT            -- start time the empty-place alert was sent for
);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);

-- id order is queue order: dropping out and signing up again goes to the back.
CREATE TABLE IF NOT EXISTS bookings (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id      INTEGER NOT NULL,
    member_id    INTEGER NOT NULL,
    status       TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name   TEXT,
    offered      INTEGER NOT NULL DEFAULT 0,  -- may claim a late free place
    reminded_for TEXT,                        -- start time already reminded about
    UNIQUE (trip_id, member_id)
);

CREATE TABLE IF NOT EXISTS mail_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    to_address TEXT NOT NULL, subject TEXT NOT NULL,
    body TEXT NOT NULL, kind TEXT NOT NULL
);
"""


class Transaction:
    """What an operation needs: the database, the settings and the time."""

    def __init__(self, connection, config, now):
        self.config = config
        self.now = now
        self._connection = connection

    def execute(self, sql, *params):
        return self._connection.execute(sql, params)

    def one(self, sql, *params):
        return self.execute(sql, *params).fetchone()

    def all(self, sql, *params):
        return self.execute(sql, *params).fetchall()

    def send(self, to_address, message):
        kind, subject, body = message
        self.execute(
            "INSERT INTO mail_queue (to_address, subject, body, kind) VALUES (?, ?, ?, ?)",
            to_address, subject, body, kind,
        )


class Database:
    def __init__(self, config):
        self.config = config
        self.outbox = config.data_dir / "outbox"
        self.outbox.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._connection = sqlite3.connect(
            config.data_dir / "club.db", isolation_level=None, check_same_thread=False
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        with self._lock:
            now = clock.now(self.config.data_dir)
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield Transaction(self._connection, self.config, now)
                self._connection.execute("COMMIT")
            except BaseException:
                self._connection.execute("ROLLBACK")
                raise
            try:
                self._deliver_mail()
            except OSError:
                # The change is saved and the mail stays queued for the next pass.
                logging.exception("Could not write to the outbox")

    def _deliver_mail(self):
        """Write queued mail as files. Anything that fails is retried next time."""
        for row in self._connection.execute("SELECT * FROM mail_queue ORDER BY id").fetchall():
            message = {
                "to": row["to_address"],
                "subject": row["subject"],
                "body": row["body"],
                "kind": row["kind"],
            }
            partial = self.config.data_dir / "mail.partial"
            partial.write_text(json.dumps(message, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(partial, self.outbox / f"{row['id']:08d}.json")
            self._connection.execute("DELETE FROM mail_queue WHERE id = ?", (row["id"],))

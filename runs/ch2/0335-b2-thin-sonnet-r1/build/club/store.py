"""The database, and the outbox that emails are written to."""
import json
import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1
);
-- Login links and sessions. Only a hash of each secret is kept.
CREATE TABLE IF NOT EXISTS tokens (
    hash TEXT PRIMARY KEY,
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
    seen_free INTEGER NOT NULL,              -- free places when last settled
    empty_alert_sent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members,
    PRIMARY KEY (trip_id, member_id)
);
-- One row per member on a trip; a guest is part of it. id is the queue order,
-- so dropping out and signing up again goes to the back.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    UNIQUE (trip_id, member_id)
);
-- Kept apart from bookings so that rejoining does not repeat a reminder.
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    starts_at TEXT NOT NULL,
    PRIMARY KEY (trip_id, member_id, starts_at)
);
-- Emails waiting to be written to the outbox folder.
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL
);
"""


class Store:
    def __init__(self, data_dir):
        self.outbox = data_dir / "outbox"
        self.outbox.mkdir(parents=True, exist_ok=True)
        self.partial = data_dir / "partial-mail.tmp"
        self.lock = threading.RLock()
        self.db = sqlite3.connect(data_dir / "club.db", timeout=30,
                                  check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        """One change at a time, all or nothing; then send the mail it queued."""
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield self.db
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            finally:
                self._flush_mail()

    def _flush_mail(self):
        # The file name comes from the row id, so writing again after a crash
        # replaces the same file instead of sending a second copy.
        for row in self.db.execute("SELECT * FROM mail ORDER BY id").fetchall():
            message = {"to": row["recipient"], "subject": row["subject"],
                       "body": row["body"], "kind": row["kind"]}
            try:
                self.partial.write_text(json.dumps(message))
                os.replace(self.partial, self.outbox / f"{row['id']:08d}.json")
            except OSError as error:
                print(f"could not write mail, will retry: {error}", flush=True)
                return
            self.db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))

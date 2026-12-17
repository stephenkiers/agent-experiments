"""The database, and the outbox of emails waiting to be written.

An email is queued in the same transaction as the change it reports, then
written to DATA_DIR/outbox/ after the commit. So a change that fails sends
nothing, and a crash cannot lose the email for a change that succeeded.
"""
import json
import logging
import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    email      TEXT NOT NULL,
    name       TEXT NOT NULL,
    phone      TEXT NOT NULL,
    organiser  INTEGER NOT NULL,
    removed_at TEXT             -- set instead of deleting, to keep trip history
);
CREATE UNIQUE INDEX IF NOT EXISTS members_email
    ON members (email) WHERE removed_at IS NULL;

-- Login tokens and sessions. Only hashes are kept.
CREATE TABLE IF NOT EXISTS credentials (
    hash       TEXT PRIMARY KEY,
    kind       TEXT NOT NULL,   -- 'login' or 'session'
    member_id  INTEGER NOT NULL REFERENCES members (id),
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trips (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    title     TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places    INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);

-- One queue per trip, in order of signing up (id). The first `places` rows
-- have a place and the rest are waiting.
CREATE TABLE IF NOT EXISTS signups (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id      INTEGER NOT NULL REFERENCES trips (id),
    member_id    INTEGER NOT NULL REFERENCES members (id),
    reminded_for TEXT,          -- the start time a reminder was sent for
    UNIQUE (trip_id, member_id)
);

CREATE TABLE IF NOT EXISTS outbox (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL
);
"""


class Store:
    """One SQLite connection, used by one thread at a time.

    That is ample for a club of this size, and it means two people can never
    both be given the last place.
    """

    def __init__(self, data_dir):
        self._outbox_dir = data_dir / "outbox"
        self._outbox_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(data_dir / "club.db", isolation_level=None,
                                   check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        """Commit on success, roll back on any exception, then send any mail."""
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield self._db
                self._db.execute("COMMIT")
            except BaseException:
                self._db.rollback()
                raise
            self.flush_outbox()

    def flush_outbox(self):
        """Write queued emails to files. A failure is logged and retried later."""
        with self._lock:
            try:
                rows = self._db.execute("SELECT id, message FROM outbox ORDER BY id").fetchall()
                for row in rows:
                    self._write_email(row["id"], row["message"])
                    self._db.execute("DELETE FROM outbox WHERE id = ?", (row["id"],))
            except (OSError, sqlite3.Error):
                logging.exception("Could not write the outbox; will try again")

    def _write_email(self, number, message):
        # Written elsewhere first, so a reader never sees half a file.
        temporary = self._outbox_dir.parent / "outbox.tmp"
        temporary.write_text(message, encoding="utf-8")
        os.replace(temporary, self._outbox_dir / f"{number:010d}.json")


def queue_email(db, to, kind, subject, body):
    message = json.dumps({"to": to, "subject": subject, "body": body, "kind": kind})
    db.execute("INSERT INTO outbox (message) VALUES (?)", (message,))

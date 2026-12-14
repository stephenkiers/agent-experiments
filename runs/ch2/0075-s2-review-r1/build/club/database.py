"""SQLite storage. One connection, used by one thread at a time."""

import os
import sqlite3
import threading
from contextlib import contextmanager

# Each entry upgrades the database by one version. Never edit a released entry:
# add a new one, so that existing members, trips and waiting lists carry over.
MIGRATIONS = [
"""
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL COLLATE NOCASE,
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    -- Removed members are kept so that past trips still show who came.
    removed   INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS members_current_email
    ON members (email) WHERE removed = 0;

-- Only hashes of login tokens and sessions are stored.
CREATE TABLE IF NOT EXISTS login_tokens (
    hash       TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members (id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash       TEXT PRIMARY KEY,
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

-- A trip's sign-ups. seq gives the order people signed up.
CREATE TABLE IF NOT EXISTS signups (
    seq       INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id   INTEGER NOT NULL REFERENCES trips (id),
    member_id INTEGER NOT NULL REFERENCES members (id),
    UNIQUE (trip_id, member_id)
);

CREATE TABLE IF NOT EXISTS reminders_sent (
    trip_id   INTEGER NOT NULL REFERENCES trips (id),
    member_id INTEGER NOT NULL REFERENCES members (id),
    PRIMARY KEY (trip_id, member_id)
);

-- Emails decided on but not yet written to the outbox. See mail.py.
CREATE TABLE IF NOT EXISTS mail_queue (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL
);
""",
"""
ALTER TABLE trips ADD COLUMN meeting_point TEXT NOT NULL DEFAULT '';
ALTER TABLE trips ADD COLUMN leader        TEXT NOT NULL DEFAULT '';
ALTER TABLE trips ADD COLUMN distance      TEXT NOT NULL DEFAULT '';
ALTER TABLE trips ADD COLUMN difficulty    TEXT NOT NULL DEFAULT '';
ALTER TABLE trips ADD COLUMN back_by       TEXT NOT NULL DEFAULT '';
ALTER TABLE trips ADD COLUMN what_to_bring TEXT NOT NULL DEFAULT '';
ALTER TABLE trips ADD COLUMN description   TEXT NOT NULL DEFAULT '';

-- Who has a place is now stored: close to the start, a free place waits to be
-- accepted, so it no longer follows from sign-up order.
ALTER TABLE signups ADD COLUMN status TEXT NOT NULL DEFAULT 'waiting';
UPDATE signups SET status = 'going' WHERE
    (SELECT COUNT(*) FROM signups AS earlier
      WHERE earlier.trip_id = signups.trip_id AND earlier.seq < signups.seq)
    < (SELECT places FROM trips WHERE trips.id = signups.trip_id);

ALTER TABLE mail_queue ADD COLUMN name TEXT;

-- Login links sent (or that would have been) in the last hour, per address.
CREATE TABLE login_requests (
    email TEXT NOT NULL COLLATE NOCASE,
    at    TEXT NOT NULL
);

-- Who did what, and when. actor_id is NULL for things the service did itself.
CREATE TABLE history (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    at        TEXT NOT NULL,
    actor_id  INTEGER REFERENCES members (id),
    action    TEXT NOT NULL,
    member_id INTEGER REFERENCES members (id),
    trip_id   INTEGER REFERENCES trips (id),
    detail    TEXT NOT NULL
);
""",
]


class Database:
    def __init__(self, path):
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute("PRAGMA journal_mode = WAL")
        self._upgrade(path)

    def _upgrade(self, path):
        version = self._connection.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            raise RuntimeError("this data was saved by a newer version of the service")
        has_data = self._connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'members'"
        ).fetchone()
        if has_data and version < len(MIGRATIONS):
            self.copy_to(path.with_name(f"{path.name}.before-upgrade-{version}"))
        for number, migration in enumerate(MIGRATIONS[version:], start=version + 1):
            self._connection.executescript(
                f"BEGIN; {migration}; PRAGMA user_version = {number}; COMMIT;"
            )

    def copy_to(self, path):
        """Write a complete, consistent copy of the database."""
        partial = path.with_name(path.name + ".partial")
        partial.unlink(missing_ok=True)
        with self._lock:
            target = sqlite3.connect(partial)
            try:
                self._connection.backup(target)
            finally:
                target.close()
        os.replace(partial, path)

    def close(self):
        with self._lock:
            self._connection.close()

    @contextmanager
    def transaction(self):
        """Run a block alone against the database; all of it happens or none."""
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield self._connection
                self._connection.execute("COMMIT")
            except BaseException:
                if self._connection.in_transaction:
                    self._connection.execute("ROLLBACK")
                raise

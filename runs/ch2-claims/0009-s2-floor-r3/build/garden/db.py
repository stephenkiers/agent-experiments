"""SQLite storage. One connection, used by one request at a time.

That is plenty for a group of this size, and it means two treasurers can never
act on the same claim at once.
"""

import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT    NOT NULL UNIQUE,
    name      TEXT    NOT NULL,
    treasurer INTEGER NOT NULL DEFAULT 0,
    active    INTEGER NOT NULL DEFAULT 1
);
-- Only hashes of login tokens and sessions are kept.
CREATE TABLE IF NOT EXISTS login_tokens (
    hash       TEXT    PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members(id),
    expires_at TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash       TEXT    PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members(id),
    expires_at TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id        INTEGER NOT NULL REFERENCES members(id),
    amount_pence     INTEGER NOT NULL,
    description      TEXT    NOT NULL,
    spent_on         TEXT    NOT NULL,
    status           TEXT    NOT NULL DEFAULT 'submitted'
                     CHECK (status IN ('submitted', 'approved', 'rejected', 'paid')),
    submitted_at     TEXT    NOT NULL,
    decided_at       TEXT,
    decided_by       INTEGER REFERENCES members(id),
    rejection_reason TEXT,
    paid_at          TEXT,
    paid_by          INTEGER REFERENCES members(id)
);
"""


class Database:
    def __init__(self, path):
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        """Commit if the block succeeds, roll back if it raises."""
        with self._lock, self._conn:
            yield self._conn

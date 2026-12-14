"""The SQLite database kept under DATA_DIR."""

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    name      TEXT    NOT NULL,
    treasurer INTEGER NOT NULL,
    active    INTEGER NOT NULL DEFAULT 1   -- 0 once removed; claims are kept
);
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT    PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members(id),
    expires_at TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    session_hash TEXT    PRIMARY KEY,
    member_id    INTEGER NOT NULL REFERENCES members(id),
    expires_at   TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id    INTEGER NOT NULL REFERENCES members(id),
    amount_pence INTEGER NOT NULL,
    description  TEXT    NOT NULL,
    spent_on     TEXT    NOT NULL,
    status       TEXT    NOT NULL DEFAULT 'submitted'
                 CHECK (status IN ('submitted', 'approved', 'rejected', 'paid')),
    submitted_at TEXT    NOT NULL,
    decided_at   TEXT,
    decided_by   INTEGER REFERENCES members(id),
    reason       TEXT,
    paid_at      TEXT,
    paid_by      INTEGER REFERENCES members(id)
);
"""


class Store:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(
            self.data_dir / "garden.db", check_same_thread=False, isolation_level=None
        )
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript(SCHEMA)
        self._lock = threading.Lock()

    @contextmanager
    def transaction(self):
        """One request at a time, all or nothing. Plenty for a group of this size."""
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield self._db
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise

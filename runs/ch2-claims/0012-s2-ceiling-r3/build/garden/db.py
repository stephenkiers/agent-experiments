"""The database: one SQLite file, used by one thread at a time.

Every change is made inside `transaction()`, so a change and the mail it
causes are saved together or not at all, and survive a hard stop.
"""

import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL UNIQUE,
    name      TEXT NOT NULL,
    treasurer INTEGER NOT NULL,
    examiner  INTEGER NOT NULL,
    active    INTEGER NOT NULL DEFAULT 1   -- 0 once removed; never deleted
);
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    session_hash TEXT PRIMARY KEY,
    member_id    INTEGER NOT NULL,
    expires_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
    seq              INTEGER PRIMARY KEY AUTOINCREMENT,
    id               TEXT NOT NULL UNIQUE,  -- e.g. 2027-001
    member_id        INTEGER NOT NULL,
    created_at       TEXT NOT NULL,
    status           TEXT NOT NULL,
    amount           INTEGER NOT NULL,      -- pence
    miles            INTEGER,
    description      TEXT NOT NULL,
    spent_on         TEXT NOT NULL,
    receipt          TEXT,
    category         TEXT NOT NULL,
    rejection_reason TEXT,
    first_approver   INTEGER,
    approved_at      TEXT,
    overdue_notified INTEGER NOT NULL DEFAULT 0,
    reference        TEXT,
    paid_on          TEXT
);
CREATE TABLE IF NOT EXISTS history (
    seq      INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id TEXT NOT NULL,
    at       TEXT NOT NULL,
    by       INTEGER NOT NULL,
    what     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claim_numbers (year INTEGER PRIMARY KEY, last INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS mail (          -- waiting to be sent
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    address TEXT NOT NULL,
    subject TEXT NOT NULL,
    body    TEXT NOT NULL,
    kind    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notes (name TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class Database:
    def __init__(self, path):
        self._lock = threading.RLock()
        self._after_commit = []
        self._connection = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA synchronous = FULL")
        self._connection.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        with self._lock:
            self._after_commit = []
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield
                self._connection.execute("COMMIT")
            except BaseException:
                self._connection.execute("ROLLBACK")
                raise
            for action in self._after_commit:
                action()

    def after_commit(self, action):
        """Run `action` once the current transaction is safely saved."""
        self._after_commit.append(action)

    def run(self, sql, *values):
        return self._connection.execute(sql, values)

    def one(self, sql, *values):
        return self.run(sql, *values).fetchone()

    def all(self, sql, *values):
        return self.run(sql, *values).fetchall()

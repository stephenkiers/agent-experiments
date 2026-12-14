"""SQLite storage. One connection, used by one thread at a time."""

import sqlite3
import threading
from contextlib import contextmanager

_SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL UNIQUE,
    name      TEXT NOT NULL,
    treasurer INTEGER NOT NULL,
    examiner  INTEGER NOT NULL,
    removed   INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash      TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL,
    created   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash      TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL,
    created   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
    id               TEXT PRIMARY KEY,
    member_id        INTEGER NOT NULL,
    amount           INTEGER NOT NULL,          -- pence
    description      TEXT NOT NULL,
    spent_on         TEXT NOT NULL,
    category         TEXT NOT NULL,
    receipt          TEXT,
    miles            INTEGER,
    status           TEXT NOT NULL,
    submitted_at     TEXT NOT NULL,
    approvers        TEXT NOT NULL DEFAULT '[]', -- member ids, this round only
    approved_at      TEXT,
    overdue_sent     INTEGER NOT NULL DEFAULT 0,
    paid_on          TEXT,
    reference        TEXT,
    rejection_reason TEXT,
    history          TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS mail_queue (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject   TEXT NOT NULL,
    body      TEXT NOT NULL,
    kind      TEXT NOT NULL
);
-- Settings, claim number counters and the date of the last digest.
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path):
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(
            path, check_same_thread=False, isolation_level=None)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA journal_mode=WAL")
        # A commit must survive the server being stopped hard.
        self._connection.execute("PRAGMA synchronous=FULL")
        self._connection.executescript(_SCHEMA)

    @contextmanager
    def locked(self):
        """Hold the database across several steps. May be nested."""
        with self._lock:
            yield

    @contextmanager
    def transaction(self):
        """All of the changes inside happen, or none. Do not nest."""
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield
                self._connection.execute("COMMIT")
            except BaseException:
                self._connection.execute("ROLLBACK")
                raise

    def execute(self, sql, *values):
        with self._lock:
            return self._connection.execute(sql, values).lastrowid

    def all(self, sql, *values):
        with self._lock:
            return self._connection.execute(sql, values).fetchall()

    def one(self, sql, *values):
        rows = self.all(sql, *values)
        return rows[0] if rows else None

    def get_meta(self, key):
        row = self.one("SELECT value FROM meta WHERE key = ?", key)
        return row["value"] if row else None

    def set_meta(self, key, value):
        self.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
                     key, str(value))

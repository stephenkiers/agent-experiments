"""SQLite storage. One connection, used by one thread at a time."""

import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,      -- email with capitals ignored
    name TEXT NOT NULL,
    treasurer INTEGER NOT NULL DEFAULT 0,
    examiner INTEGER NOT NULL DEFAULT 0,
    removed INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (
    member_id INTEGER NOT NULL,
    at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT NOT NULL UNIQUE,             -- year and count, e.g. 2027-001
    member_id INTEGER NOT NULL,
    amount_pence INTEGER NOT NULL,
    miles INTEGER,
    description TEXT NOT NULL,
    spent_on TEXT NOT NULL,
    category TEXT NOT NULL,
    receipt TEXT,
    status TEXT NOT NULL,
    submitted_at TEXT NOT NULL,          -- first sending; resubmitting keeps it
    approved_at TEXT,
    rejection_reason TEXT,
    paid_on TEXT,
    reference TEXT,
    overdue_sent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS approvals (
    claim_seq INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    at TEXT NOT NULL,
    PRIMARY KEY (claim_seq, member_id)
);
CREATE TABLE IF NOT EXISTS history (
    n INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_seq INTEGER NOT NULL,
    at TEXT NOT NULL,
    member_id INTEGER NOT NULL,
    what TEXT NOT NULL,
    details TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claim_counts (
    year INTEGER PRIMARY KEY,
    last INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value INTEGER NOT NULL               -- pence, or days
);
CREATE TABLE IF NOT EXISTS state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mail (        -- emails not yet handed over
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL,
    expires_at TEXT                      -- give up after this (login links)
);
"""


class Database:
    def __init__(self, data_dir):
        os.makedirs(data_dir, exist_ok=True)
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(
            os.path.join(data_dir, "garden.db"),
            check_same_thread=False,
            isolation_level=None,
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        """Everything inside is saved together, or not at all if it raises."""
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield self._connection
                self._connection.execute("COMMIT")
            except BaseException:
                self._connection.execute("ROLLBACK")
                raise

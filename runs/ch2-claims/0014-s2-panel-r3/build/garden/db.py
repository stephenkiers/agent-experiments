"""SQLite storage. Money is held in pence; times as ISO 8601 UTC strings."""
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,           -- lower case, for matching
    name TEXT NOT NULL,
    treasurer INTEGER NOT NULL DEFAULT 0,
    examiner INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1         -- 0 once removed; never deleted
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members(id),
    created_at TEXT NOT NULL,
    usable INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members(id),
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL REFERENCES members(id),
    amount INTEGER NOT NULL,
    description TEXT NOT NULL,
    spent_on TEXT NOT NULL,
    category TEXT NOT NULL,
    receipt TEXT,
    miles TEXT,
    status TEXT NOT NULL,
    reason TEXT,
    paid_on TEXT,
    reference TEXT,
    submitted_on TEXT NOT NULL,               -- UK date of the first submission
    approved_at TEXT,
    overdue_sent INTEGER NOT NULL DEFAULT 0
);
-- Approvals of the claim as it now stands; cleared when it is resubmitted.
CREATE TABLE IF NOT EXISTS approvals (
    claim_id INTEGER NOT NULL REFERENCES claims(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (claim_id, member_id)
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id INTEGER NOT NULL REFERENCES claims(id),
    at TEXT NOT NULL,
    member_id INTEGER NOT NULL REFERENCES members(id),
    what TEXT NOT NULL,
    details TEXT NOT NULL                     -- JSON object
);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS digest_days (day TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS mail_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL
);
"""


class Database:
    """One connection shared by all threads, used one transaction at a time."""

    def __init__(self, path):
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        with self.lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield self.conn
                self.conn.execute("COMMIT")
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise

"""The SQLite database under DATA_DIR. All access goes through transaction()."""
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,          -- lower case
    name TEXT NOT NULL,
    treasurer INTEGER NOT NULL DEFAULT 0,
    examiner INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1    -- 0 once removed; rows are never deleted
);
CREATE TABLE IF NOT EXISTS login_tokens (
    member_id INTEGER PRIMARY KEY,       -- one row each, so only the newest link works
    hash TEXT NOT NULL UNIQUE,
    expires TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (member_id INTEGER NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL,
    created TEXT NOT NULL,
    expires TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL,
    amount INTEGER NOT NULL,             -- pence
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    spent_on TEXT NOT NULL,
    receipt TEXT,
    miles TEXT,
    status TEXT NOT NULL,
    first_sent TEXT NOT NULL,            -- UK date of the first submission
    waiting_since TEXT NOT NULL,         -- when it last became 'submitted'
    approved_at TEXT,
    rejection_reason TEXT,
    paid_on TEXT,
    reference TEXT,
    overdue_told INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS approvals (
    claim_id INTEGER NOT NULL,
    treasurer_id INTEGER NOT NULL,
    PRIMARY KEY (claim_id, treasurer_id)
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id INTEGER NOT NULL,
    at TEXT NOT NULL,
    who INTEGER NOT NULL,
    what TEXT NOT NULL,
    detail TEXT NOT NULL                 -- JSON object with anything else worth keeping
);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS mail_queue (id INTEGER PRIMARY KEY AUTOINCREMENT, message TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS state (name TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class Database:
    def __init__(self, data_dir):
        Path(data_dir).mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(Path(data_dir) / "garden.db", check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)
        self.lock = threading.RLock()

    @contextmanager
    def transaction(self):
        """One caller at a time; commits on success, rolls back on any error."""
        with self.lock, self.connection:
            yield self.connection

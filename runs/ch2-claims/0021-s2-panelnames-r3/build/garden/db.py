"""SQLite storage. All money columns are pence; all times are UTC text."""

import sqlite3
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,      -- lower-cased, so capitals don't matter
    name      TEXT NOT NULL,
    treasurer INTEGER NOT NULL DEFAULT 0,
    examiner  INTEGER NOT NULL DEFAULT 0,
    removed   INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (
    member_id INTEGER NOT NULL,
    at        TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    session_hash TEXT PRIMARY KEY,
    member_id    INTEGER NOT NULL,
    expires_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
    seq              INTEGER PRIMARY KEY AUTOINCREMENT,  -- order received
    id               TEXT NOT NULL UNIQUE,               -- e.g. 2027-001
    member_id        INTEGER NOT NULL,
    amount           INTEGER NOT NULL,
    description      TEXT NOT NULL,
    spent_on         TEXT NOT NULL,
    category         TEXT NOT NULL,
    receipt          TEXT,
    miles            INTEGER,
    status           TEXT NOT NULL,
    rejection_reason TEXT,
    paid_on          TEXT,
    reference        TEXT,
    first_sent_on    TEXT NOT NULL,
    approved_at      TEXT,
    overdue_notified INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS approvals (
    claim_id  TEXT NOT NULL,
    member_id INTEGER NOT NULL,
    at        TEXT NOT NULL,
    PRIMARY KEY (claim_id, member_id)
);
CREATE TABLE IF NOT EXISTS history (
    claim_id  TEXT NOT NULL,
    at        TEXT NOT NULL,
    member_id INTEGER NOT NULL,
    what      TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claim_numbers (
    year INTEGER PRIMARY KEY,
    last INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS digest_days (
    day TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS mail_queue (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject   TEXT NOT NULL,
    body      TEXT NOT NULL,
    kind      TEXT NOT NULL,
    queued_at TEXT NOT NULL,
    attempts  INTEGER NOT NULL DEFAULT 0,
    retry_at  REAL NOT NULL DEFAULT 0    -- real (not now.txt) time, in seconds
);
"""


class Database:
    """One connection shared by all threads; callers hold App.lock while using it."""

    def __init__(self, path):
        self.connection = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.connection.execute("COMMIT")
        except BaseException:
            self.connection.execute("ROLLBACK")
            raise

    def run(self, sql, *values):
        return self.connection.execute(sql, values)

    def one(self, sql, *values):
        return self.connection.execute(sql, values).fetchone()

    def all(self, sql, *values):
        return self.connection.execute(sql, values).fetchall()

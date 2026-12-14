"""The SQLite database under DATA_DIR."""

import sqlite3
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL,
    email_key TEXT NOT NULL,              -- lower-cased, for matching
    name      TEXT,                       -- NULL shows as the email address
    treasurer INTEGER NOT NULL DEFAULT 0,
    examiner  INTEGER NOT NULL DEFAULT 0,
    removed   INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS current_email ON members (email_key) WHERE removed = 0;

CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (member_id INTEGER NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS claims (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,  -- the claim number
    member_id        INTEGER NOT NULL,
    amount           INTEGER NOT NULL,                   -- pence
    miles            INTEGER,                            -- mileage claims only
    mileage_rate     INTEGER,                            -- pence a mile, as applied
    description      TEXT NOT NULL,
    spent_on         TEXT NOT NULL,
    category         TEXT NOT NULL,
    receipt          TEXT,
    status           TEXT NOT NULL,
    first_sent_at    TEXT NOT NULL,
    approved_at      TEXT,                               -- the final approval
    rejection_reason TEXT,
    paid_on          TEXT,
    reference        TEXT,
    overdue_sent     INTEGER NOT NULL DEFAULT 0
);
-- Approvals of the current submission; cleared on rejection.
CREATE TABLE IF NOT EXISTS approvals (
    claim_id  INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (claim_id, member_id)
);
-- Never updated or deleted: this is the audit trail.
CREATE TABLE IF NOT EXISTS history (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id  INTEGER NOT NULL,
    at        TEXT NOT NULL,
    member_id INTEGER NOT NULL,
    action    TEXT NOT NULL,
    detail    TEXT NOT NULL                              -- JSON object
);

CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS digest_days (day TEXT PRIMARY KEY);

-- Mail waiting to be delivered. Rows are deleted once sent.
CREATE TABLE IF NOT EXISTS mail (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL,
    recipient TEXT NOT NULL,
    subject   TEXT NOT NULL,
    body      TEXT NOT NULL,
    kind      TEXT NOT NULL,
    created_at TEXT NOT NULL,
    attempts  INTEGER NOT NULL DEFAULT 0,
    retry_at  REAL NOT NULL DEFAULT 0                    -- real time, not the test clock
);
"""


def connect(path):
    # One connection shared between threads; App.lock serialises its use.
    db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
        db.execute("COMMIT")
    except BaseException:
        db.execute("ROLLBACK")
        raise

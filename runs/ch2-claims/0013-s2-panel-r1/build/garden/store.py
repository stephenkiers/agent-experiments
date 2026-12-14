"""The SQLite database under DATA_DIR."""

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,   -- lower-cased, for matching
    name      TEXT NOT NULL,
    treasurer INTEGER NOT NULL DEFAULT 0,
    examiner  INTEGER NOT NULL DEFAULT 0,
    active    INTEGER NOT NULL DEFAULT 1   -- 0 once removed; never deleted
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (member_id INTEGER NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id      INTEGER NOT NULL,
    pence          INTEGER NOT NULL,
    description    TEXT NOT NULL,
    spent_on       TEXT NOT NULL,
    category       TEXT NOT NULL,
    receipt        TEXT,
    status         TEXT NOT NULL,
    submitted_on   TEXT NOT NULL,     -- date first sent in
    approved_at    TEXT,
    reason         TEXT,
    paid_on        TEXT,
    reference      TEXT,
    overdue_sent   INTEGER NOT NULL DEFAULT 0
);
-- Every step taken on a claim. Rows are only ever added.
CREATE TABLE IF NOT EXISTS history (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id INTEGER NOT NULL,
    at       TEXT NOT NULL,
    who      INTEGER NOT NULL,
    what     TEXT NOT NULL,
    details  TEXT NOT NULL            -- JSON
);
-- Approvals that count towards the claim's current submission.
CREATE TABLE IF NOT EXISTS approvals (
    claim_id INTEGER NOT NULL, treasurer_id INTEGER NOT NULL,
    PRIMARY KEY (claim_id, treasurer_id)
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS settings_history (
    at TEXT NOT NULL, who INTEGER NOT NULL, key TEXT NOT NULL,
    old TEXT NOT NULL, new TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS mail_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT, message TEXT NOT NULL
);
"""


def open_database(data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    # One connection shared by all threads; App.lock serialises its use.
    db = sqlite3.connect(data_dir / "garden.db", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db

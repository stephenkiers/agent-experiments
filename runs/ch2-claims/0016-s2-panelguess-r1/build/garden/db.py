"""The SQLite database in DATA_DIR.

All access happens while holding App.lock, so there is one connection.
"""

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,
    name      TEXT NOT NULL,
    treasurer INTEGER NOT NULL DEFAULT 0,
    examiner  INTEGER NOT NULL DEFAULT 0,
    removed   INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members,
    email_key  TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    dead       INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id    INTEGER NOT NULL REFERENCES members,
    amount       INTEGER NOT NULL,
    miles        INTEGER,
    category     TEXT NOT NULL,
    description  TEXT NOT NULL,
    spent_on     TEXT NOT NULL,
    receipt      TEXT,
    status       TEXT NOT NULL,
    submitted_at TEXT NOT NULL,
    approved_at  TEXT,
    reason       TEXT,
    paid_on      TEXT,
    reference    TEXT,
    overdue_sent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS approvals (
    claim_id     INTEGER NOT NULL REFERENCES claims,
    treasurer_id INTEGER NOT NULL REFERENCES members,
    approved_at  TEXT NOT NULL,
    PRIMARY KEY (claim_id, treasurer_id)
);
CREATE TABLE IF NOT EXISTS history (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id  INTEGER NOT NULL REFERENCES claims,
    at        TEXT NOT NULL,
    member_id INTEGER NOT NULL REFERENCES members,
    what      TEXT NOT NULL,
    details   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS digests (day TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS mail (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL REFERENCES members,
    kind      TEXT NOT NULL,
    recipient TEXT NOT NULL,
    subject   TEXT NOT NULL,
    body      TEXT NOT NULL
);
"""


def open_database(path):
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db

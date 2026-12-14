"""The SQLite database. Money is held in pence and times as Unix seconds."""
import os
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,      -- lower-cased, for matching
    name TEXT NOT NULL,
    treasurer INTEGER NOT NULL DEFAULT 0,
    examiner INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1    -- 0 once removed; never deleted
);
CREATE TABLE IF NOT EXISTS login_tokens (
    token_hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members(id),
    requested_at REAL NOT NULL,
    usable INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    member_id INTEGER NOT NULL REFERENCES members(id),
    expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id INTEGER NOT NULL REFERENCES members(id),
    amount INTEGER NOT NULL,
    miles INTEGER,
    description TEXT NOT NULL,
    spent_on TEXT NOT NULL,
    category TEXT NOT NULL,
    receipt TEXT,
    status TEXT NOT NULL,
    first_sent_at REAL NOT NULL,
    approved_at REAL,
    overdue_sent INTEGER NOT NULL DEFAULT 0,
    rejection_reason TEXT,
    paid_on TEXT,
    reference TEXT
);
-- Approvals that currently count. The permanent record is `history`.
CREATE TABLE IF NOT EXISTS approvals (
    claim_id INTEGER NOT NULL REFERENCES claims(id),
    treasurer_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (claim_id, treasurer_id)
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id INTEGER NOT NULL REFERENCES claims(id),
    at REAL NOT NULL,
    member_id INTEGER NOT NULL REFERENCES members(id),
    what TEXT NOT NULL,
    details TEXT NOT NULL                -- JSON object
);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS digest_days (day TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL,
    member_id INTEGER                    -- set only for login links
);
"""


def connect(data_dir):
    os.makedirs(data_dir, exist_ok=True)
    conn = sqlite3.connect(os.path.join(data_dir, "garden.db"), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn

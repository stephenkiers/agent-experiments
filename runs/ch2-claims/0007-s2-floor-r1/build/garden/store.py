"""The database: one SQLite file under DATA_DIR."""

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    email      TEXT NOT NULL,             -- as typed; mail is sent here
    email_key  TEXT NOT NULL UNIQUE,      -- casefolded; used to find people
    name       TEXT NOT NULL,
    treasurer  INTEGER NOT NULL,
    active     INTEGER NOT NULL DEFAULT 1 -- removed members stay, for the records
);
-- Only hashes of login tokens and sessions are kept.
CREATE TABLE IF NOT EXISTS login_tokens (
    hash       TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members(id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash       TEXT PRIMARY KEY,
    member_id  INTEGER NOT NULL REFERENCES members(id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id        INTEGER NOT NULL REFERENCES members(id),
    pence            INTEGER NOT NULL,    -- money is never stored as a float
    description      TEXT NOT NULL,
    spent_on         TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'submitted'
                     CHECK (status IN ('submitted', 'approved', 'rejected', 'paid')),
    submitted_at     TEXT NOT NULL,
    decided_at       TEXT,
    decided_by       INTEGER REFERENCES members(id),
    rejection_reason TEXT,
    paid_at          TEXT,
    paid_by          INTEGER REFERENCES members(id)
);
"""


def connect(data_dir: Path) -> sqlite3.Connection:
    # One connection is shared between request threads; the web layer takes a lock.
    db = sqlite3.connect(data_dir / "garden.db", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db

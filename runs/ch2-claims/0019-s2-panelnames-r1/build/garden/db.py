"""The SQLite database, DATA_DIR/garden.db."""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,     -- email without regard to capitals
    name TEXT NOT NULL,
    treasurer INTEGER NOT NULL DEFAULT 0,
    examiner INTEGER NOT NULL DEFAULT 0,
    removed INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claims (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT NOT NULL UNIQUE,            -- year and count, e.g. 2027-001
    member_id INTEGER NOT NULL REFERENCES members(id),
    amount INTEGER NOT NULL,            -- pence
    miles INTEGER,
    rate INTEGER,                       -- pence per mile, for mileage claims
    description TEXT NOT NULL,
    description_key TEXT NOT NULL,      -- for spotting duplicates
    spent_on TEXT NOT NULL,
    category TEXT NOT NULL,
    receipt TEXT,
    sent_at TEXT NOT NULL,
    status TEXT NOT NULL,
    rejection_reason TEXT,
    approved_at TEXT,
    paid_on TEXT,
    reference TEXT,
    overdue_sent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS claim_numbers (year INTEGER PRIMARY KEY, last INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS approvals (
    claim_id TEXT NOT NULL, member_id INTEGER NOT NULL, at TEXT NOT NULL,
    PRIMARY KEY (claim_id, member_id)
);
CREATE TABLE IF NOT EXISTS history (
    n INTEGER PRIMARY KEY AUTOINCREMENT, claim_id TEXT NOT NULL, at TEXT NOT NULL,
    by_member INTEGER NOT NULL, what TEXT NOT NULL, details TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS history_claim ON history (claim_id);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS settings_history (
    n INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL,
    member_id INTEGER NOT NULL, changes TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mail (     -- emails not yet delivered
    id INTEGER PRIMARY KEY AUTOINCREMENT, recipient TEXT NOT NULL, subject TEXT NOT NULL,
    body TEXT NOT NULL, kind TEXT NOT NULL, next_attempt TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS digest_days (day TEXT PRIMARY KEY);
"""


def connect(path):
    # One connection shared by all threads; App.work() makes them take turns.
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db

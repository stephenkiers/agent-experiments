"""All data lives in DATA_DIR/club.db (SQLite).

Use `with store.transaction() as db:` for every read or write. Transactions run
one at a time, so "count the places, then take one" cannot race. When the block
ends normally the change is on disk and survives the process being killed; if it
raises, nothing is changed.

To change the schema, append to MIGRATIONS. Never edit an entry already there.
"""
import os
import sqlite3
import threading
from contextlib import contextmanager

MIGRATIONS = [
    """
    CREATE TABLE members (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        name      TEXT NOT NULL,
        email     TEXT,                -- NULL once erased
        email_key TEXT UNIQUE,         -- emails.key(email)
        phone     TEXT NOT NULL DEFAULT '',
        organiser INTEGER NOT NULL DEFAULT 0,
        active    INTEGER NOT NULL DEFAULT 1
    );
    CREATE TABLE sessions (
        token_hash TEXT PRIMARY KEY,
        member_id  INTEGER NOT NULL REFERENCES members(id),
        expires_at TEXT NOT NULL
    );
    CREATE TABLE jobs (
        id      INTEGER PRIMARY KEY AUTOINCREMENT,
        kind    TEXT NOT NULL,
        key     TEXT NOT NULL,
        due_at  TEXT NOT NULL,
        payload TEXT NOT NULL,
        UNIQUE (kind, key)
    );
    -- Mail not yet sent. A row is deleted once the sender has accepted it.
    CREATE TABLE mail (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        message         TEXT NOT NULL,  -- the JSON dict handed to the sender
        about           TEXT,           -- optional label, for mail.withdraw()
        created_at      TEXT NOT NULL,
        expires_at      TEXT,
        next_attempt_at TEXT NOT NULL,
        attempts        INTEGER NOT NULL DEFAULT 0,
        last_error      TEXT,
        gave_up         INTEGER NOT NULL DEFAULT 0
    );
    """,
    """
    CREATE TABLE login_links (
        token_hash TEXT PRIMARY KEY,
        member_id  INTEGER NOT NULL REFERENCES members(id),
        expires_at TEXT NOT NULL
    );
    -- For the throttle. Holds addresses of non-members too, so only as hashes.
    CREATE TABLE link_requests (
        email_hash TEXT NOT NULL,
        at         TEXT NOT NULL
    );
    CREATE TABLE log (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        at        TEXT NOT NULL,
        actor_id  INTEGER REFERENCES members(id),
        action    TEXT NOT NULL,
        member_id INTEGER REFERENCES members(id),
        trip_id   INTEGER
    );
    CREATE TRIGGER log_no_update BEFORE UPDATE ON log
        BEGIN SELECT RAISE(ABORT, 'the log cannot be changed'); END;
    CREATE TRIGGER log_no_delete BEFORE DELETE ON log
        BEGIN SELECT RAISE(ABORT, 'the log cannot be changed'); END;
    """,
    """
    CREATE TABLE trips (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        title     TEXT NOT NULL,
        starts_at TEXT NOT NULL,
        places    INTEGER NOT NULL,
        cancelled INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE trip_contacts (
        trip_id   INTEGER NOT NULL REFERENCES trips(id),
        member_id INTEGER NOT NULL REFERENCES members(id),
        PRIMARY KEY (trip_id, member_id)
    );
    -- One row per member on a trip; a guest is part of their member's row.
    -- The waiting list is in id order.
    CREATE TABLE bookings (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        trip_id    INTEGER NOT NULL REFERENCES trips(id),
        member_id  INTEGER NOT NULL REFERENCES members(id),
        status     TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
        guest_name TEXT,
        UNIQUE (trip_id, member_id)
    );
    """,
    """
    -- Who has had the reminder for a trip's present start time.
    CREATE TABLE reminders (
        trip_id   INTEGER NOT NULL REFERENCES trips(id),
        member_id INTEGER NOT NULL REFERENCES members(id),
        PRIMARY KEY (trip_id, member_id)
    );
    """,
]


class Store:
    def __init__(self, data_dir):
        os.makedirs(data_dir, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(
            os.path.join(data_dir, "club.db"), isolation_level=None,
            check_same_thread=False, timeout=30)
        self._db.row_factory = sqlite3.Row
        for pragma in ("journal_mode=WAL", "synchronous=FULL", "fullfsync=ON", "foreign_keys=ON", "secure_delete=ON"):
            self._db.execute("PRAGMA " + pragma)
        self._migrate()

    def _migrate(self):
        done = self._db.execute("PRAGMA user_version").fetchone()[0]
        for number, script in enumerate(MIGRATIONS[done:], start=done + 1):
            try:
                self._db.executescript(f"BEGIN IMMEDIATE; {script}; PRAGMA user_version={number}; COMMIT;")
            except sqlite3.Error:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    @contextmanager
    def transaction(self):
        with self._lock:
            if self._db.in_transaction:
                raise RuntimeError("transaction() cannot be nested; pass `db` down instead")
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield self._db
                self._db.execute("COMMIT")
            finally:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")

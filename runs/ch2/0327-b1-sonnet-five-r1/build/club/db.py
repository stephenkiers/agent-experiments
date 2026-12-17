"""SQLite storage.

Rules for using it:

* All changes go through `with db.transaction() as conn:`. Transactions run one
  at a time, so "check there is a place, then take it" is safe inside one. It
  commits when the block ends and rolls back if it raises.
* A committed transaction survives the process being killed.
* Do not open a transaction inside another one, and do not do slow things
  (such as sending mail) inside one.
* To change the schema, append to MIGRATIONS. Never edit an entry that exists.
"""

import sqlite3
import threading
from contextlib import contextmanager

MIGRATIONS = [
    # 1: members, sessions and the mail waiting to be sent.
    """
    CREATE TABLE members (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        name       TEXT NOT NULL,
        email      TEXT NOT NULL,
        email_key  TEXT UNIQUE,            -- members.email_key(); NULL once erased
        phone      TEXT NOT NULL DEFAULT '',
        organiser  INTEGER NOT NULL DEFAULT 0,
        active     INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL
    );
    CREATE TABLE sessions (
        token_hash TEXT PRIMARY KEY,
        member_id  INTEGER NOT NULL REFERENCES members(id),
        expires_at TEXT NOT NULL
    );
    CREATE TABLE mail (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        uid             TEXT NOT NULL,     -- names the outbox file
        recipient       TEXT NOT NULL,
        subject         TEXT NOT NULL,
        body            TEXT NOT NULL,
        kind            TEXT NOT NULL,
        reply_to        TEXT,              -- JSON array, or NULL
        created_at      TEXT NOT NULL,
        expires_at      TEXT,              -- not worth sending from this time on
        next_attempt_at TEXT NOT NULL,
        attempts        INTEGER NOT NULL DEFAULT 0,
        last_error      TEXT,
        gave_up         INTEGER NOT NULL DEFAULT 0
    );
    """,
    # 2: login links, the login-link throttle and the organiser log.
    """
    CREATE TABLE login_links (
        token_hash TEXT PRIMARY KEY,
        member_id  INTEGER NOT NULL REFERENCES members(id),
        expires_at TEXT NOT NULL
    );
    CREATE TABLE login_requests (
        email_key TEXT NOT NULL,
        at        TEXT NOT NULL
    );
    CREATE INDEX login_requests_key ON login_requests (email_key);
    CREATE TABLE log (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        at        TEXT NOT NULL,
        actor_id  INTEGER REFERENCES members(id),  -- NULL: the service itself
        action    TEXT NOT NULL,
        member_id INTEGER REFERENCES members(id),
        trip_id   INTEGER
    );
    CREATE TRIGGER log_no_update BEFORE UPDATE ON log
    BEGIN SELECT RAISE(ABORT, 'the log cannot be changed'); END;
    CREATE TRIGGER log_no_delete BEFORE DELETE ON log
    BEGIN SELECT RAISE(ABORT, 'the log cannot be changed'); END;
    """,
    # 3: trips, their contacts and who is on them.
    """
    CREATE TABLE trips (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        title      TEXT NOT NULL,
        starts_at  TEXT NOT NULL,
        places     INTEGER NOT NULL,
        cancelled  INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    );
    CREATE TABLE trip_contacts (
        trip_id   INTEGER NOT NULL REFERENCES trips(id),
        member_id INTEGER NOT NULL REFERENCES members(id),
        PRIMARY KEY (trip_id, member_id)
    );
    CREATE TABLE bookings (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,  -- also the queue order
        trip_id    INTEGER NOT NULL REFERENCES trips(id),
        member_id  INTEGER NOT NULL REFERENCES members(id),
        status     TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
        guest_name TEXT,                                -- NULL: no guest
        UNIQUE (trip_id, member_id)
    );
    """,
    # 4: reminders already sent, and what each unsent mail is about.
    """
    CREATE TABLE reminders (
        trip_id   INTEGER NOT NULL REFERENCES trips(id),
        member_id INTEGER NOT NULL REFERENCES members(id),
        starts_at TEXT NOT NULL,    -- the start time they were reminded of
        PRIMARY KEY (trip_id, member_id)
    );
    ALTER TABLE mail ADD COLUMN trip_id INTEGER;    -- reminders and offers only
    ALTER TABLE mail ADD COLUMN member_id INTEGER;
    """,
]


class Database:
    def __init__(self, path):
        self._path = path
        self._write_lock = threading.Lock()
        self._local = threading.local()
        self._migrate()

    def _connect(self):
        conn = sqlite3.connect(self._path, timeout=30, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA synchronous = FULL")
        conn.execute("PRAGMA fullfsync = ON")  # macOS; ignored elsewhere
        return conn

    @contextmanager
    def transaction(self):
        """A connection that holds the only write lock until the block ends."""
        if getattr(self._local, "writing", False):
            raise RuntimeError("transaction() cannot be nested")
        with self._write_lock:
            self._local.writing = True
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE")
                yield conn
                conn.execute("COMMIT")
            finally:
                conn.close()  # closing without a COMMIT rolls back
                self._local.writing = False

    @contextmanager
    def read(self):
        """A read-only view of the data as it was at the first query."""
        conn = self._connect()
        try:
            conn.execute("PRAGMA query_only = ON")
            conn.execute("BEGIN")
            yield conn
        finally:
            conn.close()

    def _migrate(self):
        conn = self._connect()
        try:
            conn.execute("PRAGMA journal_mode = WAL")  # readers don't block the writer
            conn.execute("BEGIN IMMEDIATE")
            done = conn.execute("PRAGMA user_version").fetchone()[0]
            for number, script in enumerate(MIGRATIONS[done:], start=done + 1):
                # executescript() would commit early, so run one statement at a time.
                for statement in _statements(script):
                    conn.execute(statement)
                conn.execute(f"PRAGMA user_version = {number}")
            conn.execute("COMMIT")
        finally:
            conn.close()


def _statements(script):
    pending = ""
    for line in script.splitlines(keepends=True):
        pending += line
        if sqlite3.complete_statement(pending):
            yield pending
            pending = ""
    if pending.strip():
        yield pending

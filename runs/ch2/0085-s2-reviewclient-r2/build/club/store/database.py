"""The SQLite database. All access goes through `Database.transaction()`."""

from __future__ import annotations

import contextlib
import os
import sqlite3
import threading
from typing import Iterator, Mapping, Sequence

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    unlisted INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
-- queue_no gives first come, first served.
CREATE TABLE IF NOT EXISTS bookings (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    status TEXT NOT NULL,
    guests TEXT NOT NULL,
    queue_no INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
-- The trip time each member has been reminded about.
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    starts_at TEXT NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS logins (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL,
    recipient TEXT NOT NULL,
    member_id INTEGER NOT NULL,
    trip_id INTEGER,
    kind TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    reply_to TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TEXT NOT NULL,
    first_failed_at TEXT,
    last_attempt_at TEXT,
    error TEXT
);
CREATE INDEX IF NOT EXISTS mail_due ON mail (status, next_attempt_at);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    by_id INTEGER,
    action TEXT NOT NULL,
    trip_id INTEGER,
    member_id INTEGER,
    details TEXT NOT NULL
);
"""


class Database:
    def __init__(self, data_dir: str) -> None:
        """Open (creating if need be) DATA_DIR/club.db. Raises sqlite3.Error."""
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(
            os.path.join(data_dir, "club.db"), isolation_level=None, check_same_thread=False
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)

    @contextlib.contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """One thread at a time; everything is committed together or not at all.

        Raises sqlite3.Error, and re-raises whatever the block raised.
        """
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
                self._conn.execute("COMMIT")
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise

    def close(self) -> None:
        """Waits for any transaction in progress."""
        with self._lock:
            self._conn.close()


def update_columns(conn: sqlite3.Connection, table: str, row_id: int,
                   changes: Mapping[str, object], allowed: Sequence[str]) -> None:
    """Set the given columns of one row. Raises ValueError for a column not in `allowed`."""
    for column, value in changes.items():
        if column not in allowed:
            raise ValueError(f"{table}.{column} cannot be updated")
        conn.execute(f"UPDATE {table} SET {column} = ? WHERE id = ?", (value, row_id))

"""The SQLite database and the outbox. Everything is saved under DATA_DIR."""
import json
import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1   -- removed members are kept for trip history
);
CREATE TABLE IF NOT EXISTS credentials (
    hash TEXT PRIMARY KEY,              -- only hashes of tokens are stored
    kind TEXT NOT NULL,                 -- 'login' or 'session'
    member_id INTEGER NOT NULL REFERENCES members,
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    empty_alert_sent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members,
    PRIMARY KEY (trip_id, member_id)
);
-- One row per member per trip. A guest is part of the member's booking.
-- The id gives the queue order: dropping out and rejoining goes to the back.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members,
    status TEXT NOT NULL,               -- 'going' or 'waiting'
    guest_name TEXT,
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
-- Mail waiting to be written to the outbox.
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL
);
"""


class Store:
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.outbox = data_dir / "outbox"
        self.outbox.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.db = sqlite3.connect(
            data_dir / "club.db", check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        """One change at a time: all of it is saved, or none. Then send its mail."""
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield self.db
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            finally:
                self._deliver()

    def _deliver(self):
        for row in self.db.execute("SELECT * FROM mail ORDER BY id").fetchall():
            message = {"to": row["recipient"], "subject": row["subject"],
                       "body": row["body"], "kind": row["kind"]}
            # Written aside and moved, so a reader never sees half a file.
            partial = self.data_dir / "mail.partial"
            partial.write_text(json.dumps(message, ensure_ascii=False), "utf-8")
            os.replace(partial, self.outbox / f"{row['id']:08d}.json")
            self.db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))

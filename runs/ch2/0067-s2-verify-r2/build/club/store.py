"""SQLite storage and the outgoing mail folder.

All work happens inside `Store.transaction()`, one at a time, so two people can
never be given the same place. Emails are saved in the same transaction as the
change they describe and written to DATA_DIR/outbox/ after it commits: a
refused or failed request sends nothing, and a crash loses nothing.
"""
import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    email     TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name      TEXT NOT NULL,
    phone     TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active    INTEGER NOT NULL DEFAULT 1       -- 0: removed from the club
);
CREATE TABLE IF NOT EXISTS credentials (       -- login links and sessions
    hash      TEXT PRIMARY KEY,
    kind      TEXT NOT NULL,                   -- 'login' or 'session'
    member_id INTEGER NOT NULL REFERENCES members(id),
    expires   INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    title             TEXT NOT NULL,
    description       TEXT NOT NULL,
    starts_at         INTEGER NOT NULL,
    places            INTEGER NOT NULL,
    cancelled         INTEGER NOT NULL DEFAULT 0,
    alert_sent        INTEGER NOT NULL DEFAULT 0,  -- empty-place email, once
    alert_checked_for INTEGER                      -- start time last checked
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id   INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS bookings (          -- id order is queue order
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id    INTEGER NOT NULL REFERENCES trips(id),
    member_id  INTEGER NOT NULL REFERENCES members(id),
    status     TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminders (         -- who has been reminded
    trip_id   INTEGER NOT NULL REFERENCES trips(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    starts_at INTEGER NOT NULL,                -- the start time they were told
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS outbox (            -- emails not yet written out
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    kind    TEXT NOT NULL,
    address TEXT NOT NULL,
    subject TEXT NOT NULL,
    body    TEXT NOT NULL
);
"""


class Transaction:
    def __init__(self, db, config, now):
        self.db = db
        self.config = config
        self.now = now

    def run(self, sql, *values):
        return self.db.execute(sql, values)

    def one(self, sql, *values):
        return self.run(sql, *values).fetchone()

    def all(self, sql, *values):
        return self.run(sql, *values).fetchall()

    def mail(self, kind, address, subject, body):
        self.run(
            "INSERT INTO outbox (kind, address, subject, body) VALUES (?, ?, ?, ?)",
            kind, address, subject, body,
        )


class Store:
    def __init__(self, data_dir, config, clock):
        self.config = config
        self.clock = clock
        self.outbox = Path(data_dir) / "outbox"
        self.outbox.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(
            Path(data_dir) / "club.db",
            isolation_level=None,  # we say BEGIN and COMMIT ourselves
            check_same_thread=False,
            timeout=10,
        )
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield Transaction(self._db, self.config, self.clock.now())
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise

    def deliver_mail(self):
        with self._lock:
            for row in self._db.execute("SELECT * FROM outbox ORDER BY id").fetchall():
                message = {
                    "to": row["address"],
                    "subject": row["subject"],
                    "body": row["body"],
                    "kind": row["kind"],
                }
                target = self.outbox / f"{row['id']:08d}-{row['kind']}.json"
                partial = target.with_suffix(".tmp")
                partial.write_text(json.dumps(message, indent=2), encoding="utf-8")
                os.replace(partial, target)
                self._db.execute("DELETE FROM outbox WHERE id = ?", (row["id"],))

    def close(self):
        self._db.close()

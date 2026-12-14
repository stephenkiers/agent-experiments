"""SQLite storage, upgrades and the outgoing mail queue.

All access goes through `Store.transaction()`, one caller at a time. Emails are
queued in the same transaction as the change they describe, then written to
DATA_DIR/outbox/ after it commits, so a crash can neither lose an email nor send
one for a change that did not happen.

To change what is stored, append a step to MIGRATIONS. Never edit a step that
has been released: existing databases will not run it again.
"""
import json
import logging
import os
import sqlite3
import threading
from contextlib import contextmanager

DATABASE = "club.db"

MIGRATIONS = [
    # 1: the first release. (It did not record a version, hence IF NOT EXISTS.)
    """
    CREATE TABLE IF NOT EXISTS members (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        email     TEXT NOT NULL,
        name      TEXT NOT NULL,
        phone     TEXT NOT NULL,
        organiser INTEGER NOT NULL,
        removed   INTEGER NOT NULL DEFAULT 0
    );
    CREATE UNIQUE INDEX IF NOT EXISTS current_member_email ON members (email) WHERE removed = 0;
    CREATE TABLE IF NOT EXISTS credentials (
        hash      TEXT PRIMARY KEY,
        kind      TEXT NOT NULL,
        member_id INTEGER NOT NULL REFERENCES members (id),
        expires   INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS trips (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        title     TEXT NOT NULL,
        starts_at INTEGER NOT NULL,
        places    INTEGER NOT NULL,
        cancelled INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS signups (
        seq          INTEGER PRIMARY KEY AUTOINCREMENT,
        trip_id      INTEGER NOT NULL REFERENCES trips (id),
        member_id    INTEGER NOT NULL REFERENCES members (id),
        reminded_for INTEGER,
        UNIQUE (trip_id, member_id)
    );
    CREATE TABLE IF NOT EXISTS mail_queue (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        recipient TEXT NOT NULL,
        subject   TEXT NOT NULL,
        body      TEXT NOT NULL,
        kind      TEXT NOT NULL
    );
    """,
    # 2: trip details, stored places, history, login limits.
    """
    ALTER TABLE trips ADD COLUMN meeting_point TEXT NOT NULL DEFAULT '';
    ALTER TABLE trips ADD COLUMN distance TEXT NOT NULL DEFAULT '';
    ALTER TABLE trips ADD COLUMN difficulty TEXT NOT NULL DEFAULT '';
    ALTER TABLE trips ADD COLUMN cost TEXT NOT NULL DEFAULT '';
    ALTER TABLE trips ADD COLUMN what_to_bring TEXT NOT NULL DEFAULT '';
    ALTER TABLE trips ADD COLUMN description TEXT NOT NULL DEFAULT '';
    ALTER TABLE trips ADD COLUMN roster_for INTEGER;
    ALTER TABLE signups ADD COLUMN going INTEGER NOT NULL DEFAULT 0;
    UPDATE signups SET going = 1 WHERE (
        SELECT COUNT(*) FROM signups AS earlier
        WHERE earlier.trip_id = signups.trip_id AND earlier.seq < signups.seq
    ) < (SELECT places FROM trips WHERE trips.id = signups.trip_id);
    ALTER TABLE mail_queue ADD COLUMN file TEXT NOT NULL DEFAULT '';
    -- Sessions used to last 180 days; they now last 90.
    UPDATE credentials SET expires = expires - 7776000 WHERE kind = 'session';
    CREATE TABLE login_requests (email TEXT NOT NULL, at INTEGER NOT NULL);
    CREATE TABLE history (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        at        INTEGER NOT NULL,
        actor_id  INTEGER REFERENCES members (id),   -- empty: the service or its operator
        action    TEXT NOT NULL,
        trip_id   INTEGER REFERENCES trips (id),
        member_id INTEGER REFERENCES members (id),
        detail    TEXT NOT NULL
    );
    CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    """,
]


def _statements(script):
    """Split a script so that it can run inside one transaction."""
    statement = ""
    for line in script.splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            yield statement
            statement = ""


class Store:
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self._outbox = os.path.join(data_dir, "outbox")
        os.makedirs(self._outbox, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(
            os.path.join(data_dir, DATABASE), check_same_thread=False, isolation_level=None
        )
        self._db.row_factory = sqlite3.Row
        self.mail_failing = False
        self._upgrade()
        self._db.execute("PRAGMA foreign_keys = ON")

    def _upgrade(self):
        version = self._db.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            raise ValueError("The database was written by a newer version of this service.")
        if version == len(MIGRATIONS):
            return
        if self._db.execute("SELECT 1 FROM sqlite_master WHERE name = 'members'").fetchone():
            folder = os.path.join(self.data_dir, "backups")
            os.makedirs(folder, exist_ok=True)
            self.copy_to(os.path.join(folder, f"before-upgrade-from-{version}.db"))
        for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
            self._db.execute("BEGIN IMMEDIATE")
            try:
                for statement in _statements(script):
                    self._db.execute(statement)
                self._db.execute(f"PRAGMA user_version = {number}")
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise

    def copy_to(self, path):
        """Write a complete, consistent copy of the database."""
        target = sqlite3.connect(path + ".tmp")
        try:
            with self._lock:
                self._db.backup(target)
        finally:
            target.close()
        os.replace(path + ".tmp", path)

    @contextmanager
    def transaction(self):
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield self._db
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise
            self._write_queued_mail()

    def flush_mail(self):
        with self._lock:
            self._write_queued_mail()

    def _write_queued_mail(self):
        """Write queued emails to the outbox. Failures stay queued for a later try."""
        try:
            for row in self._db.execute("SELECT * FROM mail_queue ORDER BY id").fetchall():
                name = row["file"] or f"{row['id']:020d}"
                path = os.path.join(self._outbox, f"{name}.json")
                message = {
                    "to": row["recipient"],
                    "subject": row["subject"],
                    "body": row["body"],
                    "kind": row["kind"],
                }
                os.makedirs(self._outbox, exist_ok=True)
                with open(path + ".tmp", "w", encoding="utf-8") as file:
                    json.dump(message, file)
                os.replace(path + ".tmp", path)
                self._db.execute("DELETE FROM mail_queue WHERE id = ?", (row["id"],))
            self.mail_failing = False
        except (OSError, sqlite3.Error):
            if not self.mail_failing:
                logging.exception("Could not write to the outbox; will keep trying")
            self.mail_failing = True

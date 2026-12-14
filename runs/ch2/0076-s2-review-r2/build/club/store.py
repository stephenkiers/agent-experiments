"""The database, and the outgoing mail that goes with it.

All work happens inside `Store.transaction()`, one at a time. That is plenty for
a club of a few hundred and means two people can never take the same last place.

Emails are first saved in the database as part of the same transaction as the
change they report, and only then written to DATA_DIR/outbox/. A crash can
therefore not lose an email or send one for a change that did not happen.
"""
import json
import logging
import os
import sqlite3
import threading
from contextlib import contextmanager

from .schema import MIGRATIONS


class Transaction:
    def __init__(self, db, clock, config):
        self.db = db
        self.config = config
        self._clock = clock
        self._now = None

    @property
    def now(self):
        """Read once, so that one piece of work sees a single time."""
        if self._now is None:
            self._now = self._clock.now()
        return self._now

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def mail(self, to, kind, subject, body):
        self.run("INSERT INTO outbox (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
                 to, subject, body, kind)


class Store:
    def __init__(self, data_dir, clock, config):
        self.clock = clock
        self.config = config
        self.backup_dir = config.backup_dir or os.path.join(data_dir, "backups")
        self.outbox_dir = os.path.join(data_dir, "outbox")
        self.draft_path = os.path.join(data_dir, "mail.tmp")
        os.makedirs(self.outbox_dir, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(os.path.join(data_dir, "club.db"),
                                   check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys = ON")
        self._upgrade()

    def _upgrade(self):
        version = self._db.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            raise ValueError("the database was made by a newer version of this program")
        existing = self._db.execute("SELECT 1 FROM sqlite_master WHERE name = 'members'").fetchone()
        if existing and version < len(MIGRATIONS):
            self.backup(f"before-upgrade-from-{version}.db")
        for number, step in enumerate(MIGRATIONS[version:], start=version + 1):
            # All or nothing: a step that fails leaves the data as it was.
            self._db.executescript(f"BEGIN; {step} PRAGMA user_version = {number}; COMMIT;")

    def backup(self, filename):
        """Copy the whole database, safely, while the server is running."""
        os.makedirs(self.backup_dir, exist_ok=True)
        path = os.path.join(self.backup_dir, filename)
        with self._lock:
            copy = sqlite3.connect(path + ".tmp")
            try:
                self._db.backup(copy)
            finally:
                copy.close()
            os.replace(path + ".tmp", path)

    @contextmanager
    def transaction(self):
        """Commit if the block succeeds, undo everything if it raises."""
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield Transaction(self._db, self.clock, self.config)
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise
        self.deliver_mail()

    def deliver_mail(self):
        """Write waiting emails to the outbox. Failures are retried later."""
        with self._lock:
            try:
                for row in self._db.execute("SELECT * FROM outbox ORDER BY id").fetchall():
                    self._write_mail(row)
                    self._db.execute("DELETE FROM outbox WHERE id = ?", (row["id"],))
            except (OSError, sqlite3.Error):
                logging.exception("could not deliver mail; will try again")

    def _write_mail(self, row):
        message = {"to": row["recipient"], "subject": row["subject"],
                   "body": row["body"], "kind": row["kind"]}
        with open(self.draft_path, "w", encoding="utf-8") as file:
            json.dump(message, file)
        # Renaming is atomic, so the mail sender never sees half a file.
        os.replace(self.draft_path,
                   os.path.join(self.outbox_dir, f"{row['id']:08d}-{row['kind']}.json"))

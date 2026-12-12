"""Saved data: JSON records in an SQLite file, filed by kind and id.

A save is on disk when it returns, and is all or nothing, so the server can be
killed at any moment. Services save first and only then change what they hold in
memory, so nobody is ever shown something that could be lost.
"""

import json
import sqlite3
import threading
from pathlib import Path


class Store:
    def __init__(self, data_dir=None):
        """Without a data_dir nothing is kept on disk (for tests)."""
        path = ":memory:"
        if data_dir is not None:
            Path(data_dir).mkdir(mode=0o700, parents=True, exist_ok=True)
            path = Path(data_dir) / "codeduel.db"
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        self._db.execute("PRAGMA synchronous = FULL")
        # Deleted data is wiped, not just forgotten.
        self._db.execute("PRAGMA secure_delete = ON")
        with self._db:
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS records"
                " (kind TEXT, id TEXT, data TEXT NOT NULL, PRIMARY KEY (kind, id))"
            )

    def save(self, *records, delete=()):
        """Add or replace (kind, id, data) records, and delete (kind, id) ones.

        All of it happens together.
        """
        rows = [(kind, key, json.dumps(data)) for kind, key, data in records]
        with self._lock, self._db:
            # Updating in place (not REPLACE) keeps a record's age.
            self._db.executemany(
                "INSERT INTO records VALUES (?, ?, ?)"
                " ON CONFLICT (kind, id) DO UPDATE SET data = excluded.data",
                rows,
            )
            self._db.executemany("DELETE FROM records WHERE kind = ? AND id = ?", delete)

    def delete(self, kind, key):
        with self._lock, self._db:
            self._db.execute("DELETE FROM records WHERE kind = ? AND id = ?", (kind, key))

    def load(self, kind):
        """Return {id: data} for one kind, oldest first."""
        with self._lock:
            rows = self._db.execute(
                "SELECT id, data FROM records WHERE kind = ? ORDER BY rowid", (kind,)
            ).fetchall()
        return {key: json.loads(data) for key, data in rows}

    def close(self):
        with self._lock:
            self._db.close()

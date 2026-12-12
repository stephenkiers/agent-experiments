"""Saves records to disk. Knows nothing about what is in them.

A write is on disk when `write` returns, and happens completely or not at all,
so the server may be killed at any moment. The stores write before they change
what they hold in memory, so nobody is ever told about something unsaved.
"""

import json
import os
import sqlite3
import threading

FILE_NAME = "codeduel.db"


class Database:
    """Thread-safe."""

    def __init__(self, folder):
        os.makedirs(folder, exist_ok=True)
        self._lock = threading.Lock()
        self._connection = sqlite3.connect(
            os.path.join(folder, FILE_NAME), check_same_thread=False
        )
        with self._connection:
            self._connection.execute(
                "CREATE TABLE IF NOT EXISTS records"
                " (kind TEXT, key TEXT, data TEXT, PRIMARY KEY (kind, key))"
            )

    def write(self, *records, delete=()):
        """Add or replace (kind, key, data) records, all in one transaction.

        The (kind, key) records in `delete` are removed in that transaction too.
        """
        rows = [(kind, key, json.dumps(data)) for kind, key, data in records]
        with self._lock, self._connection:
            # An upsert keeps the row's place, so `read` stays in creation order.
            self._connection.executemany(
                "INSERT INTO records VALUES (?, ?, ?)"
                " ON CONFLICT (kind, key) DO UPDATE SET data = excluded.data",
                rows,
            )
            self._connection.executemany(
                "DELETE FROM records WHERE kind = ? AND key = ?", list(delete)
            )

    def delete(self, kind, key):
        """Remove one record, if it is there."""
        with self._lock, self._connection:
            self._connection.execute(
                "DELETE FROM records WHERE kind = ? AND key = ?", (kind, key)
            )

    def read(self, kind):
        """Return {key: data} for one kind of record, oldest first."""
        with self._lock:
            rows = self._connection.execute(
                "SELECT key, data FROM records WHERE kind = ? ORDER BY rowid", (kind,)
            ).fetchall()
        return {key: json.loads(data) for key, data in rows}

    def close(self):
        with self._lock:
            self._connection.close()

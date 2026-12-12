"""Saved data: JSON records in an SQLite file inside the data folder.

Stores save here before they change their own memory and before the server
replies, so nothing a client has been told can be lost by stopping the server.
"""

import json
import os
import sqlite3
import threading

FILE_NAME = "codeduel.db"


class Database:
    def __init__(self, data_dir):
        os.makedirs(data_dir, mode=0o700, exist_ok=True)
        self._connection = sqlite3.connect(
            os.path.join(data_dir, FILE_NAME), check_same_thread=False)
        self._lock = threading.Lock()
        with self._connection:
            self._connection.execute(
                "CREATE TABLE IF NOT EXISTS records"
                " (kind TEXT, key TEXT, data TEXT, PRIMARY KEY (kind, key))")

    def load(self, kind):
        """Return every (key, record) of this kind, oldest first."""
        with self._lock:
            rows = self._connection.execute(
                "SELECT key, data FROM records WHERE kind = ? ORDER BY rowid",
                (kind,)).fetchall()
        return [(key, json.loads(data)) for key, data in rows]

    def save(self, *records):
        """Add or replace (kind, key, record) entries: all of them, or none."""
        self.change(records)
    def change(self, save=(), delete=()):
        """Save records and delete (kind, key) entries: all of it, or none."""
        rows = [(kind, key, json.dumps(record)) for kind, key, record in save]
        # An upsert keeps the rowid, so a changed record keeps its age.
        with self._lock, self._connection:
            self._connection.executemany(
                "INSERT INTO records VALUES (?, ?, ?)"
                " ON CONFLICT (kind, key) DO UPDATE SET data = excluded.data",
                rows)
            self._connection.executemany(
                "DELETE FROM records WHERE kind = ? AND key = ?", list(delete))

    def delete(self, kind, key):
        with self._lock, self._connection:
            self._connection.execute(
                "DELETE FROM records WHERE kind = ? AND key = ?", (kind, key))

    def close(self):
        with self._lock:
            self._connection.close()

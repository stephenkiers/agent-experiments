"""The SQLite database. One connection, one lock: a club of 200 needs no more, and
it means two people can never take the same last place."""

from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager
from typing import Iterator

from .store import SCHEMA, Store


class Database:
    """Safe to share between threads."""

    def __init__(self, data_dir: str) -> None:
        """Open or create DATA_DIR/club.db. Raises sqlite3.Error if it can't."""
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(
            os.path.join(data_dir, "club.db"), check_same_thread=False, isolation_level=None
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)

    @contextmanager
    def transaction(self) -> Iterator[Store]:
        """All or nothing: rolls back if the block raises. Do not nest.
        Raises sqlite3.Error."""
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield Store(self._conn)
                self._conn.execute("COMMIT")
            except BaseException:
                self._conn.execute("ROLLBACK")
                raise

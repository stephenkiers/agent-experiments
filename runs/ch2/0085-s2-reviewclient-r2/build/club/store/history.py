"""The log of who did what."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Dict, List

from .. import clock
from ..models import LogAction, LogEntry, Page


def insert(conn: sqlite3.Connection, entry: LogEntry) -> None:
    """Add a log entry."""
    conn.execute(
        "INSERT INTO log (at, by_id, action, trip_id, member_id, details) VALUES (?,?,?,?,?,?)",
        (clock.iso(entry.at), entry.by_id, entry.action, entry.trip_id, entry.member_id,
         json.dumps(entry.details)))


def page(conn: sqlite3.Connection, which: Page) -> List[LogEntry]:
    """A page counted back from the newest entry, listed oldest first."""
    rows = conn.execute("SELECT * FROM log ORDER BY id DESC LIMIT ? OFFSET ?",
                        (which.limit, which.offset)).fetchall()
    return [LogEntry(clock.parse(row["at"]), row["by_id"], LogAction(row["action"]), row["trip_id"],
                     row["member_id"], json.loads(row["details"])) for row in reversed(rows)]


def member_names(conn: sqlite3.Connection, ids: List[int]) -> Dict[int, str]:
    """Names by member id."""
    return _labels(conn, "SELECT id, name FROM members WHERE id = ?", ids)


def trip_titles(conn: sqlite3.Connection, ids: List[int]) -> Dict[int, str]:
    """Titles by trip id."""
    return _labels(conn, "SELECT id, title FROM trips WHERE id = ?", ids)


def _labels(conn: sqlite3.Connection, query: str, ids: List[int]) -> Dict[int, str]:
    found: Dict[int, str] = {}
    for row_id in set(ids):
        row = conn.execute(query, (row_id,)).fetchone()
        if row:
            found[row[0]] = row[1]
    return found


def delete_older_than(conn: sqlite3.Connection, cutoff: datetime) -> None:
    """Drop entries before the cutoff."""
    conn.execute("DELETE FROM log WHERE at < ?", (clock.iso(cutoff),))

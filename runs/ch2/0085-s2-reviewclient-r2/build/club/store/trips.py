"""Trip records and their contacts."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Iterable, List, Mapping, Optional

from .. import clock
from ..fields import MAX_ID
from ..models import Member, Page, Trip
from .database import update_columns
from .members import to_member

UPDATABLE = ("title", "description", "starts_at", "places", "cancelled")


def _to_trip(row: sqlite3.Row) -> Trip:
    return Trip(row["id"], row["title"], row["description"], clock.parse(row["starts_at"]),
                row["places"], bool(row["cancelled"]))


def by_id(conn: sqlite3.Connection, trip_id: int) -> Optional[Trip]:
    """The trip, or None."""
    if not 0 < trip_id < MAX_ID:
        return None
    row = conn.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    return _to_trip(row) if row else None


def page(conn: sqlite3.Connection, now: datetime, include_past: bool, which: Page) -> List[Trip]:
    """Soonest first; trips that have started only if `include_past`."""
    rows = conn.execute(
        "SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id LIMIT ? OFFSET ?",
        (include_past, clock.iso(now), which.limit, which.offset))
    return [_to_trip(row) for row in rows]


def upcoming(conn: sqlite3.Connection, now: datetime, after_id: int, limit: int) -> List[Trip]:
    """A batch of uncancelled trips that have not started, in id order."""
    rows = conn.execute(
        "SELECT * FROM trips WHERE NOT cancelled AND starts_at > ? AND id > ? ORDER BY id LIMIT ?",
        (clock.iso(now), after_id, limit))
    return [_to_trip(row) for row in rows]


def insert(conn: sqlite3.Connection, title: str, description: str, starts_at: datetime,
           places: int) -> int:
    """Add a trip, returning its id."""
    cursor = conn.execute(
        "INSERT INTO trips (title, description, starts_at, places) VALUES (?,?,?,?)",
        (title, description, clock.iso(starts_at), places))
    assert cursor.lastrowid is not None
    return cursor.lastrowid


def update(conn: sqlite3.Connection, trip_id: int, changes: Mapping[str, object]) -> None:
    """Change columns named in UPDATABLE; others raise ValueError."""
    update_columns(conn, "trips", trip_id, changes, UPDATABLE)


def contacts(conn: sqlite3.Connection, trip_id: int) -> List[Member]:
    """The trip's contacts who are still active organisers."""
    rows = conn.execute(
        "SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id"
        " WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id", (trip_id,))
    return [to_member(row) for row in rows]


def set_contacts(conn: sqlite3.Connection, trip_id: int, member_ids: Iterable[int]) -> None:
    """Replace a trip's contacts."""
    conn.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
    conn.executemany("INSERT INTO contacts VALUES (?, ?)", [(trip_id, i) for i in set(member_ids)])


def remove_contact_everywhere(conn: sqlite3.Connection, member_id: int) -> None:
    """Stop a member being anyone's contact."""
    conn.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))

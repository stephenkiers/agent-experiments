"""Member records."""

from __future__ import annotations

import sqlite3
from typing import List, Mapping, Optional

from ..fields import MAX_ID
from ..models import Member, MemberDetails, Page
from .database import update_columns

UPDATABLE = ("email", "email_key", "name", "phone", "organiser", "unlisted", "active")


def to_member(row: sqlite3.Row) -> Member:
    """Convert a members row. Does not touch the database."""
    return Member(row["id"], row["email"], row["name"], row["phone"],
                  bool(row["organiser"]), bool(row["unlisted"]), bool(row["active"]))


def by_id(conn: sqlite3.Connection, member_id: int) -> Optional[Member]:
    """The member, removed or not, or None."""
    if not 0 < member_id < MAX_ID:
        return None
    row = conn.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    return to_member(row) if row else None


def by_email(conn: sqlite3.Connection, address: str) -> Optional[Member]:
    """Addresses match ignoring case; `address` must already have no spaces."""
    row = conn.execute("SELECT * FROM members WHERE email_key = ?", (address.lower(),)).fetchone()
    return to_member(row) if row else None


def any_exist(conn: sqlite3.Connection) -> bool:
    """Whether there has ever been a member."""
    return conn.execute("SELECT 1 FROM members LIMIT 1").fetchone() is not None


def page(conn: sqlite3.Connection, which: Page) -> List[Member]:
    """A page of members by name."""
    rows = conn.execute("SELECT * FROM members ORDER BY name, id LIMIT ? OFFSET ?",
                        (which.limit, which.offset))
    return [to_member(row) for row in rows]


def insert(conn: sqlite3.Connection, details: MemberDetails) -> int:
    """Add a member, returning the id. A duplicate address raises sqlite3.IntegrityError."""
    cursor = conn.execute(
        "INSERT INTO members (email, email_key, name, phone, organiser, unlisted)"
        " VALUES (?,?,?,?,?,?)",
        (details.email, details.email.lower(), details.name, details.phone,
         details.organiser, details.unlisted))
    assert cursor.lastrowid is not None
    return cursor.lastrowid


def update(conn: sqlite3.Connection, member_id: int, changes: Mapping[str, object]) -> None:
    """Change columns named in UPDATABLE; others raise ValueError."""
    update_columns(conn, "members", member_id, changes, UPDATABLE)


def other_organiser_exists(conn: sqlite3.Connection, member_id: int) -> bool:
    """Whether someone else is an active organiser."""
    return conn.execute("SELECT 1 FROM members WHERE organiser AND active AND id != ?",
                        (member_id,)).fetchone() is not None

"""Login links, sessions and login requests. Only hashes of tokens are stored."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Optional

from .. import clock
from ..models import Member
from .members import to_member


def add_login(conn: sqlite3.Connection, token_hash: str, member_id: int, expires: datetime) -> None:
    """Remember a login link."""
    conn.execute("INSERT INTO logins VALUES (?,?,?)", (token_hash, member_id, clock.iso(expires)))


def add_session(conn: sqlite3.Connection, token_hash: str, member_id: int,
                expires: datetime) -> None:
    """Remember a session."""
    conn.execute("INSERT INTO sessions VALUES (?,?,?)", (token_hash, member_id, clock.iso(expires)))


def login_member(conn: sqlite3.Connection, token_hash: str, now: datetime) -> Optional[Member]:
    """The active member behind an unexpired login link, else None."""
    row = conn.execute(
        "SELECT m.* FROM logins t JOIN members m ON m.id = t.member_id"
        " WHERE t.token_hash = ? AND t.expires_at > ? AND m.active",
        (token_hash, clock.iso(now))).fetchone()
    return to_member(row) if row else None


def session_member(conn: sqlite3.Connection, token_hash: str, now: datetime) -> Optional[Member]:
    """The active member behind an unexpired session, else None."""
    row = conn.execute(
        "SELECT m.* FROM sessions t JOIN members m ON m.id = t.member_id"
        " WHERE t.token_hash = ? AND t.expires_at > ? AND m.active",
        (token_hash, clock.iso(now))).fetchone()
    return to_member(row) if row else None


def end_session(conn: sqlite3.Connection, token_hash: str) -> None:
    """Forget one session."""
    conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))


def end_login_links(conn: sqlite3.Connection, member_id: int) -> None:
    """Forget a member's login links."""
    conn.execute("DELETE FROM logins WHERE member_id = ?", (member_id,))


def end_everything(conn: sqlite3.Connection, member_id: int) -> None:
    """Forget a member's sessions and login links."""
    conn.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    end_login_links(conn, member_id)


def count_requests(conn: sqlite3.Connection, email_key: str, since: datetime) -> int:
    """Requests for the address after `since`; older ones for any address are forgotten."""
    conn.execute("DELETE FROM login_requests WHERE at <= ?", (clock.iso(since),))
    row = conn.execute("SELECT COUNT(*) FROM login_requests WHERE email_key = ?",
                       (email_key,)).fetchone()
    return int(row[0])


def add_request(conn: sqlite3.Connection, email_key: str, now: datetime) -> None:
    """Count one login request."""
    conn.execute("INSERT INTO login_requests VALUES (?, ?)", (email_key, clock.iso(now)))


def delete_expired(conn: sqlite3.Connection, now: datetime) -> None:
    """Forget expired links and sessions."""
    conn.execute("DELETE FROM logins WHERE expires_at <= ?", (clock.iso(now),))
    conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (clock.iso(now),))

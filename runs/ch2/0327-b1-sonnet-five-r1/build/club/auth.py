"""Who is calling. AUTH=link uses bearer sessions; AUTH=header trusts a header.

Sending login links and logging in are in login_api.py.
"""

import hashlib
import secrets
from datetime import timedelta

from .clock import iso
from .errors import ApiError
from .members import Member, find_by_email

EMAIL_HEADER = "X-Member-Email"


def token_hash(token):
    # Only hashes are stored, so a copy of the database holds no usable sessions.
    return hashlib.sha256(token.encode("utf-8", "surrogateescape")).hexdigest()


def create_session(conn, member_id, now, days):
    token = secrets.token_urlsafe(32)
    conn.execute(
        "INSERT INTO sessions (token_hash, member_id, expires_at) VALUES (?, ?, ?)",
        (token_hash(token), member_id, iso(now + timedelta(days=days))))
    return token


def end_session(conn, token):
    conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token),))


def end_all_sessions(conn, member_id):
    conn.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))


def member_for_link(conn, token, now):
    """The active Member this login link is for, or None."""
    row = conn.execute(
        "SELECT members.* FROM login_links JOIN members ON members.id = member_id"
        " WHERE token_hash = ? AND expires_at > ? AND active = 1",
        (token_hash(token), iso(now))).fetchone()
    return Member.from_row(row) if row else None


def bearer_token(headers):
    scheme, _, token = headers.get("Authorization", "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""


def identify(conn, mode, headers, now):
    """The active Member making this request, or raise not_logged_in."""
    member = None
    if mode == "header":
        # http.server decodes headers as Latin-1; addresses arrive as UTF-8.
        address = headers.get(EMAIL_HEADER, "")
        address = address.encode("latin-1", "replace").decode("utf-8", "replace")
        if address.strip():
            member = find_by_email(conn, address)
    else:
        token = bearer_token(headers)
        if token:
            row = conn.execute(
                "SELECT members.* FROM sessions JOIN members ON members.id = member_id"
                " WHERE token_hash = ? AND expires_at > ? AND active = 1",
                (token_hash(token), iso(now))).fetchone()
            member = Member.from_row(row) if row else None
    if member is None:
        raise ApiError("not_logged_in", "Please log in.")
    return member

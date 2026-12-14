"""Login links and sessions. Only hashes of the secrets are stored."""

import hashlib
import secrets
from datetime import timedelta

from . import mail
from .clock import format_time
from .errors import Refused

LINK_DAYS = 7
SESSION_DAYS = 90


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def _issue(ctx, table, member_id, days):
    secret = secrets.token_urlsafe(32)
    ctx.db.execute(f"DELETE FROM {table} WHERE expires_at <= ?", (format_time(ctx.now),))
    ctx.db.execute(
        f"INSERT INTO {table} (hash, member_id, expires_at) VALUES (?, ?, ?)",
        (_hash(secret), member_id, format_time(ctx.now + timedelta(days=days))),
    )
    return secret


def _holder(ctx, table, secret):
    """The active member a secret belongs to, or None."""
    return ctx.db.execute(
        f"SELECT m.* FROM {table} t JOIN members m ON m.id = t.member_id "
        "WHERE t.hash = ? AND t.expires_at > ? AND m.active",
        (_hash(secret), format_time(ctx.now)),
    ).fetchone()


def request_link(ctx, email):
    member = ctx.db.execute(
        "SELECT * FROM members WHERE email = ? AND active", (email,)
    ).fetchone()
    # Unknown addresses get the same answer, so this cannot be used to find members.
    if member:
        token = _issue(ctx, "login_tokens", member["id"], LINK_DAYS)
        mail.login_link(ctx, member, token, LINK_DAYS)


def log_in(ctx, token):
    member = _holder(ctx, "login_tokens", token) if isinstance(token, str) else None
    if not member:
        raise Refused(401, "That login link is not valid or has expired. Please ask for a new one.")
    return {
        "session": _issue(ctx, "sessions", member["id"], SESSION_DAYS),
        "member_id": member["id"],
        "organiser": bool(member["organiser"]),
    }


def member_for_session(ctx, session):
    member = _holder(ctx, "sessions", session)
    if not member:
        raise Refused(401, "Please log in")
    return member


def forget(ctx, member_id):
    """Log a member out everywhere and cancel their unused links."""
    ctx.db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    ctx.db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))

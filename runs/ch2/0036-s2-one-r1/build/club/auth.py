"""Logging in by emailed link."""

import hashlib
import secrets
from datetime import timedelta

from . import clock, messages
from .errors import Refused

LINK_LIFETIME = timedelta(days=7)
SESSION_LIFETIME = timedelta(days=90)


def _hash(token):
    # Only hashes are stored, so a copy of the database cannot be used to log in.
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def _issue(unit, table, member_id, lifetime):
    token = secrets.token_urlsafe(32)
    unit.run(f"DELETE FROM {table} WHERE expires_at <= ?", clock.stamp(unit.now))
    unit.run(
        f"INSERT INTO {table} (token_hash, member_id, expires_at) VALUES (?, ?, ?)",
        _hash(token), member_id, clock.stamp(unit.now + lifetime),
    )
    return token


def _holder(unit, table, token):
    """The active member holding an unexpired token, or None."""
    return unit.one(
        f"SELECT m.* FROM {table} t JOIN members m ON m.id = t.member_id "
        "WHERE t.token_hash = ? AND t.expires_at > ? AND m.active",
        _hash(token), clock.stamp(unit.now),
    )


def request_link(unit, email):
    """Email a link if the address is a member's. The caller is not told which."""
    member = unit.one("SELECT * FROM members WHERE email = ? AND active", email.strip())
    if member:
        messages.login(unit, member, _issue(unit, "login_tokens", member["id"], LINK_LIFETIME))


def log_in(unit, token):
    member = _holder(unit, "login_tokens", token)
    if not member:
        raise Refused("That login link is not valid or has expired. Ask for a new one.", 401)
    return {
        "session": _issue(unit, "sessions", member["id"], SESSION_LIFETIME),
        "member_id": member["id"],
        "organiser": bool(member["organiser"]),
    }


def member_for_session(unit, session):
    member = _holder(unit, "sessions", session)
    if not member:
        raise Refused("Please log in.", 401)
    return member


def end_access(unit, member_id):
    unit.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    unit.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)

"""Login by emailed link. Only hashes of tokens and sessions are stored."""

import hashlib
import secrets

from . import notices, validate
from .config import LOGIN_LINK_LIFETIME, SESSION_LIFETIME
from .errors import Refused


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


def _issue(db, table, member_id, expires_at):
    token = secrets.token_urlsafe(32)
    db.execute(
        f"INSERT INTO {table} (token_hash, member_id, expires_at) VALUES (?, ?, ?)",
        (_hash(token), member_id, expires_at),
    )
    return token


def request_link(request):
    address = validate.email(request.body)
    member = request.db.execute(
        "SELECT * FROM members WHERE email = ? AND removed = 0", (address,)
    ).fetchone()
    # Same answer either way, so this cannot be used to find out who is a member.
    if member:
        expires_at = request.now + int(LOGIN_LINK_LIFETIME.total_seconds())
        token = _issue(request.db, "login_tokens", member["id"], expires_at)
        notices.login_link(request.db, member, token)
    return 200, {}


def log_in(request):
    db, now = request.db, request.now
    token_hash = _hash(validate.text(request.body, "token"))
    member = db.execute(
        "SELECT members.* FROM login_tokens JOIN members ON members.id = member_id "
        "WHERE token_hash = ? AND expires_at > ? AND removed = 0",
        (token_hash, now),
    ).fetchone()
    if not member:
        raise Refused(401, "this login link is not valid, has been used or has expired")

    db.execute("DELETE FROM login_tokens WHERE token_hash = ? OR expires_at <= ?",
               (token_hash, now))
    db.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
    expires_at = now + int(SESSION_LIFETIME.total_seconds())
    return 200, {
        "session": _issue(db, "sessions", member["id"], expires_at),
        "member_id": member["id"],
        "organiser": bool(member["organiser"]),
    }


def member_for(db, authorization, now):
    """The member named by an `Authorization: Bearer <session>` header."""
    scheme, _, session = (authorization or "").partition(" ")
    member = None
    if scheme.lower() == "bearer":
        member = db.execute(
            "SELECT members.* FROM sessions JOIN members ON members.id = member_id "
            "WHERE token_hash = ? AND expires_at > ? AND removed = 0",
            (_hash(session.strip()), now),
        ).fetchone()
    if not member:
        raise Refused(401, "please log in")
    return member

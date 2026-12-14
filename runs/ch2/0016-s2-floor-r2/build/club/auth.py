"""Logging in by emailed link, and sessions."""
import hashlib
import secrets

from . import messages, validation
from .errors import Refused

LOGIN_LINK_SECONDS = 60 * 60
SESSION_SECONDS = 180 * 24 * 60 * 60
MAX_UNUSED_LINKS = 5  # stops someone flooding a member's inbox


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def _issue(conn, kind, member_id, expires_at):
    secret = secrets.token_urlsafe(32)
    conn.execute("INSERT INTO tokens VALUES (?, ?, ?, ?)",
                 (_hash(secret), kind, member_id, expires_at))
    return secret


def _lookup(conn, kind, secret, now):
    """The member holding a live token of this kind, or None."""
    return conn.execute(
        "SELECT members.* FROM tokens JOIN members ON members.id = tokens.member_id "
        "WHERE hash = ? AND kind = ? AND expires_at > ? AND removed = 0",
        (_hash(secret), kind, now),
    ).fetchone()


def request_link(conn, now, data):
    """Email a login link. Says nothing about whether the address is a member."""
    address = validation.email(data)
    member = conn.execute(
        "SELECT * FROM members WHERE email = ? AND removed = 0", (address,)).fetchone()
    if member is None:
        return
    conn.execute("DELETE FROM tokens WHERE expires_at <= ?", (now,))
    unused = conn.execute(
        "SELECT COUNT(*) FROM tokens WHERE member_id = ? AND kind = 'login'",
        (member["id"],)).fetchone()[0]
    if unused < MAX_UNUSED_LINKS:
        token = _issue(conn, "login", member["id"], now + LOGIN_LINK_SECONDS)
        messages.login_link(conn, member, token)


def log_in(conn, now, data):
    token = data.get("token")
    member = _lookup(conn, "login", token, now) if isinstance(token, str) else None
    if member is None:
        raise Refused(401, "that login link is not valid or has expired")
    conn.execute("DELETE FROM tokens WHERE hash = ?", (_hash(token),))
    return {
        "session": _issue(conn, "session", member["id"], now + SESSION_SECONDS),
        "member_id": member["id"],
        "organiser": bool(member["organiser"]),
    }


def member_for_header(conn, now, authorization):
    scheme, _, session = (authorization or "").partition(" ")
    member = None
    if scheme.lower() == "bearer":
        member = _lookup(conn, "session", session.strip(), now)
    if member is None:
        raise Refused(401, "please log in")
    return member


def log_out(conn, authorization):
    session = authorization.partition(" ")[2].strip()
    conn.execute("DELETE FROM tokens WHERE hash = ?", (_hash(session),))

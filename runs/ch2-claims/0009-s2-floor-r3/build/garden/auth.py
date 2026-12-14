"""Logging in by emailed link, and the sessions that follow."""

import hashlib
import secrets
from datetime import timedelta

from . import validate
from .clock import to_text
from .errors import NotLoggedIn

LINK = "https://garden.example/login?token={}"
LINK_LIFETIME = timedelta(minutes=30)
SESSION_LIFETIME = timedelta(days=30)
# Stops someone filling a member's inbox by asking for links over and over.
MAX_UNUSED_LINKS = 5


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def _issue(conn, table, member_id, expires_at):
    """Make a new secret, store its hash in `table` and return the secret."""
    secret = secrets.token_urlsafe(32)
    conn.execute(f"INSERT INTO {table} (hash, member_id, expires_at) VALUES (?, ?, ?)",
                 (_hash(secret), member_id, to_text(expires_at)))
    return secret


def _discard_expired(conn, now):
    for table in ("login_tokens", "sessions"):
        conn.execute(f"DELETE FROM {table} WHERE expires_at <= ?", (to_text(now),))


def request_link(request):
    """Reply the same way whether or not the address is a member's."""
    address = validate.email(request.body)
    conn, now = request.conn, request.now
    _discard_expired(conn, now)
    member = conn.execute("SELECT * FROM members WHERE email = ? AND active", (address,)).fetchone()
    if member:
        unused = conn.execute("SELECT COUNT(*) FROM login_tokens WHERE member_id = ?",
                              (member["id"],)).fetchone()[0]
        if unused < MAX_UNUSED_LINKS:
            token = _issue(conn, "login_tokens", member["id"], now + LINK_LIFETIME)
            minutes = LINK_LIFETIME.seconds // 60
            request.outbox.send(
                member["email"], "Your garden claims login link",
                f"Hello {member['name']},\n\nUse this link to log in:\n{LINK.format(token)}\n\n"
                f"It works once, for {minutes} minutes. If you did not ask for it, ignore this email.\n",
                "login")
    return 200, {"message": "If that address belongs to a member, a login link has been sent."}


def log_in(request):
    token = validate.text(request.body, "token", 200)
    conn, now = request.conn, request.now
    _discard_expired(conn, now)
    member = conn.execute(
        "SELECT members.* FROM login_tokens JOIN members ON members.id = member_id "
        "WHERE hash = ? AND active", (_hash(token),)).fetchone()
    if not member:
        raise NotLoggedIn("That login link is not valid. It may have been used or have expired.")
    conn.execute("DELETE FROM login_tokens WHERE hash = ?", (_hash(token),))
    session = _issue(conn, "sessions", member["id"], now + SESSION_LIFETIME)
    return 200, {"session": session, "member_id": member["id"],
                 "treasurer": bool(member["treasurer"])}


def log_out(request):
    request.conn.execute("DELETE FROM sessions WHERE hash = ?", (_hash(request.session),))
    return 200, {}


def member_for_session(conn, session, now):
    member = conn.execute(
        "SELECT members.* FROM sessions JOIN members ON members.id = member_id "
        "WHERE hash = ? AND expires_at > ? AND active", (_hash(session), to_text(now))).fetchone()
    if not member:
        raise NotLoggedIn("Please log in.")
    return member

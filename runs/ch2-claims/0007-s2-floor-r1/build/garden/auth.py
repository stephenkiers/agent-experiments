"""Emailed login links and the sessions they open."""

import hashlib
import secrets
from datetime import timedelta

from . import validation
from .clock import stamp
from .errors import Refused

LINK_LIFETIME = timedelta(minutes=30)
SESSION_LIFETIME = timedelta(days=30)
LOGIN_URL = "https://garden.example/login?token="


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def request_link(app, request):
    address = validation.email(request.body)
    member = app.db.execute(
        "SELECT * FROM members WHERE email_key = ? AND active", (address.casefold(),)
    ).fetchone()
    # The reply is the same either way, so it does not reveal who is a member.
    if member:
        token = secrets.token_urlsafe(32)
        now = app.clock.now()
        app.db.execute("DELETE FROM login_tokens WHERE expires_at <= ?", (stamp(now),))
        app.db.execute(
            "INSERT INTO login_tokens VALUES (?, ?, ?)",
            (_hash(token), member["id"], stamp(now + LINK_LIFETIME)),
        )
        minutes = int(LINK_LIFETIME.total_seconds() // 60)
        app.outbox.send(
            member["email"],
            "login",
            "Your garden login link",
            f"Hello {member['name']},\n\nUse this link to log in:\n\n{LOGIN_URL}{token}\n\n"
            f"It works once, for {minutes} minutes. If you did not ask for it, ignore this email.\n",
        )
    return 200, {"message": "If that address belongs to a member, a login link has been sent."}


def log_in(app, request):
    token_hash = _hash(validation.text(request.body, "token", 200))
    now = app.clock.now()
    member = app.db.execute(
        "SELECT members.* FROM login_tokens JOIN members ON members.id = member_id "
        "WHERE hash = ? AND expires_at > ? AND active",
        (token_hash, stamp(now)),
    ).fetchone()
    if not member:
        raise Refused(401, "That login link is not valid. Please ask for a new one.")
    app.db.execute("DELETE FROM login_tokens WHERE hash = ?", (token_hash,))
    app.db.execute("DELETE FROM sessions WHERE expires_at <= ?", (stamp(now),))
    session = secrets.token_urlsafe(32)
    app.db.execute(
        "INSERT INTO sessions VALUES (?, ?, ?)",
        (_hash(session), member["id"], stamp(now + SESSION_LIFETIME)),
    )
    return 200, {"session": session, "member_id": member["id"], "treasurer": bool(member["treasurer"])}


def member_for(app, authorization: str):
    """The member whose live session is in the Authorization header."""
    scheme, _, session = authorization.partition(" ")
    if scheme.lower() == "bearer" and session.strip():
        member = app.db.execute(
            "SELECT members.* FROM sessions JOIN members ON members.id = member_id "
            "WHERE hash = ? AND expires_at > ? AND active",
            (_hash(session.strip()), stamp(app.clock.now())),
        ).fetchone()
        if member:
            return member
    raise Refused(401, "Please log in")


def log_out(app, request):
    session = request.authorization.partition(" ")[2].strip()
    app.db.execute("DELETE FROM sessions WHERE hash = ?", (_hash(session),))
    return 200, {}

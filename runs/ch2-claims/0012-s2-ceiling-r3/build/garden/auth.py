"""Logging in by emailed link, and sessions.

Only hashes of link tokens and sessions are stored.
"""

import hashlib
import secrets
from datetime import timedelta

from . import members, messages
from .clock import format_time, parse_time
from .errors import Refusal

LINK_LIFETIME = timedelta(minutes=30)
TREASURER_SESSION = timedelta(hours=8)  # may be on the shared laptop in the hall
MEMBER_SESSION = timedelta(days=30)


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def request_link(app, request):
    member = members.find_active(app.db, members.normalise_email(request.data.get("email")))
    if not member:
        raise Refusal(
            "That address is not on the members' list. Please ask the treasurer to add you.",
            "email", 404,
        )
    token = secrets.token_urlsafe(32)
    # Only the newest link works, so drop older ones, sent or still waiting.
    app.db.run("DELETE FROM login_tokens WHERE member_id = ?", member["id"])
    app.db.run("DELETE FROM mail WHERE kind = 'login' AND address = ?", member["email"])
    app.db.run(
        "INSERT INTO login_tokens VALUES (?, ?, ?)",
        _hash(token), member["id"], format_time(app.clock.now() + LINK_LIFETIME),
    )
    messages.login(app.mailer, member, token)
    return 200, {}


def log_in(app, request):
    token = request.data.get("token")
    row = None
    if isinstance(token, str):
        row = app.db.one("SELECT * FROM login_tokens WHERE token_hash = ?", _hash(token))
    now = app.clock.now()
    if not row or now >= parse_time(row["expires_at"]):
        raise Refusal("That link has been used or has expired. Please ask for a new one.", "token")
    app.db.run("DELETE FROM login_tokens WHERE token_hash = ?", row["token_hash"])

    member = members.get(app.db, row["member_id"])
    lifetime = TREASURER_SESSION if member["treasurer"] else MEMBER_SESSION
    session = secrets.token_urlsafe(32)
    app.db.run(
        "INSERT INTO sessions VALUES (?, ?, ?)",
        _hash(session), member["id"], format_time(now + lifetime),
    )
    return 200, {
        "session": session,
        "member_id": member["id"],
        "treasurer": bool(member["treasurer"]),
        "examiner": bool(member["examiner"]),
    }


def user_for(app, session):
    """The member behind a session, or a 401."""
    row = app.db.one("SELECT * FROM sessions WHERE session_hash = ?", _hash(session or ""))
    if row and app.clock.now() < parse_time(row["expires_at"]):
        member = members.get(app.db, row["member_id"])
        if member["active"]:
            return member
    raise Refusal("Please log in.", status=401)


def log_out(app, request):
    app.db.run("DELETE FROM sessions WHERE session_hash = ?", _hash(request.session))
    return 200, {}

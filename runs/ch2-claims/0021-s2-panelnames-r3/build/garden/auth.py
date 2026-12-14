"""Logging in by emailed link, and sessions.

Only hashes of link tokens and session keys are stored.
"""

import hashlib
import secrets
from datetime import timedelta

from . import members, notices
from .clock import format_time
from .errors import Refusal, invalid

LINK_LIFETIME = timedelta(minutes=30)
TREASURER_SESSION = timedelta(hours=8)   # treasurers may use the shared laptop
MEMBER_SESSION = timedelta(days=30)
LINKS_PER_HOUR = 5


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def request_link(app, data):
    db = app.db
    email = data.get("email")
    if not isinstance(email, str) or not email.strip():
        raise invalid("email", "Give your email address.")
    member = members.find_by_email(db, members.check_email(email))
    if not member or member["removed"]:
        raise Refusal(404, "That address is not on the member list. Please ask the treasurer.", "email")

    now = app.clock.now()
    db.run("DELETE FROM login_requests WHERE at <= ?", format_time(now - timedelta(hours=1)))
    recent = db.one("SELECT COUNT(*) FROM login_requests WHERE member_id = ?", member["id"])[0]
    if recent >= LINKS_PER_HOUR:
        raise Refusal(429, "Too many log-in links have been asked for. Please try again later.", "email")
    db.run("INSERT INTO login_requests VALUES (?,?)", member["id"], format_time(now))

    # Only the newest link works.
    db.run("DELETE FROM login_tokens WHERE member_id = ?", member["id"])
    app.mailer.forget_unsent_login_links(member["email"])
    token = secrets.token_urlsafe(32)
    db.run(
        "INSERT INTO login_tokens VALUES (?,?,?)",
        _hash(token), member["id"], format_time(now + LINK_LIFETIME),
    )
    notices.login(app.mailer, member, f"{app.site_url}/login?token={token}")


def log_in(app, data):
    db = app.db
    token = data.get("token")
    row = None
    if isinstance(token, str):
        row = db.one("SELECT * FROM login_tokens WHERE token_hash = ?", _hash(token))
    now = app.clock.now()
    if not row or row["expires_at"] <= format_time(now):
        raise Refusal(401, "That log-in link has been used or has expired. Ask for a new one.", "token")
    db.run("DELETE FROM login_tokens WHERE token_hash = ?", row["token_hash"])

    member = members.find(db, row["member_id"])
    session = secrets.token_urlsafe(32)
    lifetime = TREASURER_SESSION if member["treasurer"] else MEMBER_SESSION
    db.run("DELETE FROM sessions WHERE expires_at <= ?", format_time(now))
    db.run(
        "INSERT INTO sessions VALUES (?,?,?)",
        _hash(session), member["id"], format_time(now + lifetime),
    )
    return {
        "session": session,
        "member_id": member["id"],
        "treasurer": bool(member["treasurer"]),
        "examiner": bool(member["examiner"]),
    }


def member_for_session(app, session):
    """The logged-in member, or a 401."""
    row = None
    if session:
        row = app.db.one(
            "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
            "WHERE s.session_hash = ? AND s.expires_at > ? AND NOT m.removed",
            _hash(session), format_time(app.clock.now()),
        )
    if not row:
        raise Refusal(401, "Please log in.")
    return row


def log_out(app, session):
    app.db.run("DELETE FROM sessions WHERE session_hash = ?", _hash(session))

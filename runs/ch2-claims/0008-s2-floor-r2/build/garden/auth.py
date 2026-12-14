"""Log in by emailed link. Only hashes of tokens and sessions are stored."""

import hashlib
import os
import secrets
from datetime import timedelta

from . import clock, validate
from .errors import Refused
from .mail import Email

LINK_LIFETIME = timedelta(minutes=30)
SESSION_LIFETIME = timedelta(days=30)
MAX_LIVE_LINKS = 5  # per member, so the form cannot be used to flood someone's inbox
LINK_BASE = os.environ.get("PUBLIC_URL", "https://garden.example").rstrip("/")


def _digest(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def request_link(req):
    address = validate.email(req.body)
    now = clock.stamp(req.now)
    req.db.execute("DELETE FROM login_tokens WHERE expires_at <= ?", (now,))
    member = req.db.execute(
        "SELECT * FROM members WHERE email = ? AND active = 1", (address,)
    ).fetchone()
    # The reply is the same either way, so it does not reveal who is a member.
    if member:
        live = req.db.execute(
            "SELECT COUNT(*) FROM login_tokens WHERE member_id = ?", (member["id"],)
        ).fetchone()[0]
        if live < MAX_LIVE_LINKS:
            token = secrets.token_urlsafe(32)
            req.db.execute(
                "INSERT INTO login_tokens VALUES (?, ?, ?)",
                (_digest(token), member["id"], clock.stamp(req.now + LINK_LIFETIME)),
            )
            req.outbox.append(Email(
                to=member["email"],
                subject="Your garden expenses login link",
                body=(
                    f"Hello {member['name']},\n\n"
                    f"Use this link to log in:\n\n{LINK_BASE}/login?token={token}\n\n"
                    "It works once and expires in 30 minutes. "
                    "If you did not ask for it, you can ignore this email.\n"
                ),
                kind="login",
            ))
    return 200, {}


def log_in(req):
    token = validate.text(req.body, "token", 200)
    row = req.db.execute(
        "SELECT m.id, m.treasurer FROM login_tokens t JOIN members m ON m.id = t.member_id "
        "WHERE t.token_hash = ? AND t.expires_at > ? AND m.active = 1",
        (_digest(token), clock.stamp(req.now)),
    ).fetchone()
    if not row:
        raise Refused(401, "That login link is not valid or has expired")
    req.db.execute("DELETE FROM login_tokens WHERE token_hash = ?", (_digest(token),))
    req.db.execute("DELETE FROM sessions WHERE expires_at <= ?", (clock.stamp(req.now),))
    session = secrets.token_urlsafe(32)
    req.db.execute(
        "INSERT INTO sessions VALUES (?, ?, ?)",
        (_digest(session), row["id"], clock.stamp(req.now + SESSION_LIFETIME)),
    )
    return 200, {"session": session, "member_id": row["id"], "treasurer": bool(row["treasurer"])}


def member_for(db, authorization, now):
    """The member behind an Authorization header, or a 401."""
    scheme, _, session = (authorization or "").partition(" ")
    if scheme.lower() == "bearer" and session:
        member = db.execute(
            "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
            "WHERE s.session_hash = ? AND s.expires_at > ? AND m.active = 1",
            (_digest(session.strip()), clock.stamp(now)),
        ).fetchone()
        if member:
            return member
    raise Refused(401, "Please log in")


def log_out(req):
    session = req.authorization.partition(" ")[2].strip()
    req.db.execute("DELETE FROM sessions WHERE session_hash = ?", (_digest(session),))
    return 200, {}

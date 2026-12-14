"""Logging in with an emailed link, and sessions."""

import hashlib
import secrets
from datetime import timedelta

from . import clock, members, validate
from .errors import Refused

LINK = "https://club.example/login?token="  # the form CONTRACT.md requires
SAME_REPLY = {"message": "If that address belongs to a member, a login link is on its way."}


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def request_link(app, tx, data):
    """The reply never says whether the address belongs to a member."""
    email = validate.address(data.get("email"))
    key = members.email_key(email)
    now = app.clock.now()
    tx.execute("DELETE FROM login_requests WHERE at <= ?", (clock.iso(now - timedelta(hours=1)),))
    recent = tx.execute("SELECT COUNT(*) FROM login_requests WHERE email_key = ?",
                        (key,)).fetchone()[0]
    if recent >= app.config["login_links_per_hour"]:
        return SAME_REPLY
    tx.execute("INSERT INTO login_requests VALUES (?, ?)", (key, clock.iso(now)))
    member = members.find_by_email(tx, email)
    if member:
        token = secrets.token_urlsafe(32)
        days = app.config["login_link_days"]
        expires = now + timedelta(days=days)
        tx.execute("INSERT INTO login_tokens VALUES (?, ?, ?)",
                   (_hash(token), member["id"], clock.iso(expires)))
        app.mailer.queue(tx, "login", member["email"],
                         {"name": member["name"], "link": LINK + token, "days": days},
                         expires_at=expires)
    return SAME_REPLY


def _member_for(app, tx, table, secret):
    return tx.execute(
        f"SELECT m.* FROM {table} s JOIN members m ON m.id = s.member_id"
        " WHERE s.hash = ? AND s.expires_at > ? AND m.active = 1",
        (_hash(secret), clock.iso(app.clock.now())),
    ).fetchone()


def log_in(app, tx, data):
    """A link works as often as needed until it expires."""
    token = data.get("token")
    member = _member_for(app, tx, "login_tokens", token) if isinstance(token, str) else None
    if member is None:
        raise Refused(401, "that login link is not valid or has expired; ask for a new one")
    session = secrets.token_urlsafe(32)
    expires = app.clock.now() + timedelta(days=app.config["session_days"])
    tx.execute("INSERT INTO sessions VALUES (?, ?, ?)",
               (_hash(session), member["id"], clock.iso(expires)))
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def member_for_header(app, tx, header):
    scheme, _, session = (header or "").partition(" ")
    member = None
    if scheme.lower() == "bearer" and session:
        member = _member_for(app, tx, "sessions", session.strip())
    if member is None:
        raise Refused(401, "please log in")
    return member


def log_out(tx, member, header, data):
    """With {"everywhere": true}, also ends other sessions and unused links."""
    if validate.flag(data, "everywhere"):
        tx.execute("DELETE FROM sessions WHERE member_id = ?", (member["id"],))
        tx.execute("DELETE FROM login_tokens WHERE member_id = ?", (member["id"],))
    else:
        tx.execute("DELETE FROM sessions WHERE hash = ?",
                   (_hash(header.partition(" ")[2].strip()),))
    return {}

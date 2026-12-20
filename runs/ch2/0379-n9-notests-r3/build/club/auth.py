"""Emailed login links and sessions. Only hashes of the secrets are stored."""

import hashlib
import secrets

from . import fields, notices
from .fields import Refused

LOGIN_LINK = "https://club.example/login?token="


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


def request_link(app, address):
    """Behaves the same to the caller whether or not the address is a member's."""
    key = fields.email_key(fields.text(address, "an email address", limit=254))
    now = app.clock.now()
    app.db.run("DELETE FROM login_requests WHERE at <= ?", now - 3600)
    recent = app.db.one("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", key)[0]
    if recent >= app.settings.login_links_per_hour:
        return
    app.db.run("INSERT INTO login_requests VALUES (?, ?)", key, now)
    member = app.db.one("SELECT * FROM members WHERE email_key = ? AND active", key)
    if member:
        token = secrets.token_urlsafe(32)
        app.db.run("INSERT INTO login_tokens VALUES (?, ?, ?)", _hash(token), member["id"],
                   now + app.settings.login_link_days * 86400)
        notices.tell_member(app, "login", member, link=LOGIN_LINK + token)


def _holder(app, table, token):
    """The active member a token or session belongs to, if it has not expired."""
    return app.db.one(
        f"SELECT m.* FROM {table} t JOIN members m ON m.id = t.member_id"
        " WHERE t.token_hash = ? AND t.expires_at > ? AND m.active",
        _hash(token), app.clock.now())


def log_in(app, token):
    member = _holder(app, "login_tokens", token) if isinstance(token, str) else None
    if member is None:
        raise Refused(401, "bad_link", "That link no longer works. Please ask for a new one.")
    session = secrets.token_urlsafe(32)
    app.db.run("INSERT INTO sessions VALUES (?, ?, ?)", _hash(session), member["id"],
               app.clock.now() + app.settings.session_days * 86400)
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def member_for(app, session):
    member = _holder(app, "sessions", session) if session else None
    if member is None:
        raise Refused(401, "not_logged_in", "Please log in.")
    return member


def log_out(app, session):
    app.db.run("DELETE FROM sessions WHERE token_hash = ?", _hash(session))


def log_out_everywhere(app, member_id):
    """Also stops old login links, which may be sitting in the inbox on a lost phone."""
    app.db.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    app.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)

"""Emailed login links and sessions. Only hashes of tokens are stored."""
import datetime as dt
import hashlib
import secrets

from . import clock, mailer, members
from .errors import Refused


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def request_link(app, email):
    """Email a login link. Callers get the same answer whatever happens."""
    address = members.key(members.normalise_email(email))
    now = app.clock.now()
    hour_ago = clock.iso(now - dt.timedelta(hours=1))
    app.db.run("DELETE FROM login_requests WHERE at <= ?", hour_ago)
    recent = app.db.one("SELECT COUNT(*) AS n FROM login_requests WHERE address = ?", address)
    if recent["n"] >= app.config.login_links_per_hour:
        return
    app.db.insert("login_requests", address=address, at=clock.iso(now))
    member = app.db.one("SELECT * FROM members WHERE email_key = ? AND active = 1", address)
    if member is None:
        return
    token = secrets.token_urlsafe(32)
    expires = now + dt.timedelta(days=app.config.login_link_days)
    app.db.insert("login_tokens", hash=_hash(token), member_id=member["id"],
                  expires_at=clock.iso(expires))
    mailer.queue(app, "login", member["email"], {
        "name": member["name"],
        "link": f"{app.config.site_url.rstrip('/')}/login?token={token}",
        "days": app.config.login_link_days,
    }, member_id=member["id"])


def _member_for(app, table, token):
    """The active member a live token belongs to, or None."""
    return app.db.one(
        f"SELECT m.* FROM {table} t JOIN members m ON m.id = t.member_id "
        "WHERE t.hash = ? AND t.expires_at > ? AND m.active = 1",
        _hash(token), clock.iso(app.clock.now()))


def log_in(app, token):
    member = _member_for(app, "login_tokens", token) if isinstance(token, str) else None
    if member is None:
        raise Refused("That login link is not valid or has expired. Please ask for a new one.",
                      401)
    session = secrets.token_urlsafe(32)
    expires = app.clock.now() + dt.timedelta(days=app.config.session_days)
    app.db.insert("sessions", hash=_hash(session), member_id=member["id"],
                  expires_at=clock.iso(expires))
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def member_for_session(app, session):
    member = _member_for(app, "sessions", session) if session else None
    if member is None:
        raise Refused("Please log in.", 401)
    return member


def log_out(app, session):
    app.db.run("DELETE FROM sessions WHERE hash = ?", _hash(session))

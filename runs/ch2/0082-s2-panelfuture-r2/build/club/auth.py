"""Emailed login links and sessions. Only hashes of the secrets are stored."""
import hashlib
import secrets

from . import clock, mail, members
from .db import insert
from .errors import Refused


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def request_link(app, conn, email):
    """Mail a link if the address is a member's. The caller learns nothing."""
    if not isinstance(email, str) or not email.strip():
        raise Refused("Give an email address.", 400)
    key, now = members.email_key(email)[:254], app.clock.now()
    conn.execute("DELETE FROM login_requests WHERE at <= ?", (clock.plus(now, hours=-1),))
    recent = conn.execute("SELECT COUNT(*) FROM login_requests WHERE email_key = ?",
                          (key,)).fetchone()[0]
    if recent >= app.settings.login_links_per_hour:
        return
    insert(conn, "login_requests", email_key=key, at=now)
    member = members.find_by_email(conn, email)
    if member is None or not member["active"]:
        return
    token = secrets.token_urlsafe(32)
    days = app.settings.login_link_days
    insert(conn, "login_tokens", hash=_hash(token), member_id=member["id"],
           expires_at=clock.plus(now, days=days))
    mail.queue(app, conn, "login", member["email"], {
        "name": member["name"], "club": app.settings.club_name,
        "site": app.settings.site_url, "days": days,
        "link": f"{app.settings.site_url}/login?token={token}"}, member_id=member["id"])


def _lookup(app, conn, table, secret):
    """The active member a token or session belongs to, or None."""
    return conn.execute(
        f"SELECT members.* FROM {table} t JOIN members ON members.id = t.member_id "
        "WHERE t.hash = ? AND t.expires_at > ? AND members.active",
        (_hash(secret), app.clock.now())).fetchone()


def log_in(app, conn, token):
    member = _lookup(app, conn, "login_tokens", token) if isinstance(token, str) else None
    if member is None:
        raise Refused("That login link does not work any more. Ask for a new one.", 401)
    session = secrets.token_urlsafe(32)
    insert(conn, "sessions", hash=_hash(session), member_id=member["id"],
           expires_at=clock.plus(app.clock.now(), days=app.settings.session_days))
    return {"session": session, "member_id": member["id"],
            "organiser": bool(member["organiser"])}


def member_for(app, conn, session):
    member = _lookup(app, conn, "sessions", session) if session else None
    if member is None:
        raise Refused("Please log in.", 401)
    return member


def log_out(conn, session):
    conn.execute("DELETE FROM sessions WHERE hash = ?", (_hash(session),))


def log_out_everywhere(conn, member_id):
    conn.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))

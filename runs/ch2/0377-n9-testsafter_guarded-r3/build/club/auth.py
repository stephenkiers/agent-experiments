"""Login links and sessions. Only hashes of tokens are stored."""
import hashlib
import secrets
from datetime import timedelta

from . import clock, members
from .errors import Refused

LINK = "https://club.example/login?token="


def digest(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def request_link(app, body):
    """Behaves the same to the caller whether or not the address is a member's."""
    email = body.get("email")
    if not isinstance(email, str) or not members.email_key(email) or len(email) > 320:
        return
    key, now = members.email_key(email), app.clock.now()
    app.db.execute("DELETE FROM link_requests WHERE at <= ?",
                   (clock.to_text(now - timedelta(hours=1)),))
    count = app.db.execute(
        "SELECT COUNT(*) FROM link_requests WHERE email_key = ?", (key,)).fetchone()[0]
    if count >= app.config.login_links_per_hour:
        return
    app.db.execute("INSERT INTO link_requests VALUES (?, ?)", (key, clock.to_text(now)))
    member = members.find_by_email(app, email)
    if not member or not member["active"]:
        return
    token = secrets.token_urlsafe(24)
    expires = now + timedelta(days=app.config.login_link_days)
    app.db.execute("INSERT INTO login_tokens VALUES (?, ?, ?)",
                   (digest(token), member["id"], clock.to_text(expires)))
    app.mailer.queue("login", member["email"], {"name": member["name"], "link": LINK + token},
                     member_id=member["id"])


def _member_for(app, table, token):
    return app.db.execute(
        f"SELECT m.* FROM {table} t JOIN members m ON m.id = t.member_id"
        " WHERE t.token_hash = ? AND t.expires_at > ? AND m.active = 1",
        (digest(token), app.now_text())).fetchone()


def log_in(app, body):
    token = body.get("token")
    member = _member_for(app, "login_tokens", token) if isinstance(token, str) else None
    if not member:
        raise Refused(401, "invalid_link", "That link does not work. Please ask for a new one.")
    session = secrets.token_urlsafe(32)
    expires = app.clock.now() + timedelta(days=app.config.session_days)
    app.db.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                   (digest(session), member["id"], clock.to_text(expires)))
    return {"session": session, "member_id": member["id"],
            "organiser": bool(member["organiser"])}


def member_for_session(app, session):
    member = _member_for(app, "sessions", session) if session else None
    if not member:
        raise Refused(401, "not_logged_in", "Please log in.")
    return member


def log_out(app, session):
    app.db.execute("DELETE FROM sessions WHERE token_hash = ?", (digest(session),))


def log_out_everywhere(app, member_id):
    app.db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))

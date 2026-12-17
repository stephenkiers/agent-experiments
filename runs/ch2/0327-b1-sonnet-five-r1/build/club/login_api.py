"""Logging in by emailed link, and logging out.

A link lasts `login_link_days`, can be used any number of times, and is not
cancelled by a newer one. With AUTH=header no links are sent or accepted.
"""

import secrets
from datetime import timedelta

from . import auth
from .clock import iso
from .errors import ApiError
from .members import MAX_EMAIL, email_key, find_by_email

LINK_URL = "https://club.example/login?token="


def _text(body, name):
    value = body.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ApiError("invalid_input", f"Please give your {name}.")
    return value


def request_link(request):
    """Always the same reply, so nobody can find out who is in the club."""
    address = _text(request.body, "email")
    app = request.app
    key = email_key(address)
    if app.env.auth != "link" or len(key) > MAX_EMAIL:
        return {}
    with app.db.transaction() as conn:
        now = app.clock.now()
        hour_ago = iso(now - timedelta(hours=1))
        conn.execute("DELETE FROM login_requests WHERE at <= ?", (hour_ago,))
        # Counted whether or not the address belongs to a member. Refused
        # requests are not counted, so asking again does not extend the wait.
        sent = conn.execute("SELECT COUNT(*) FROM login_requests WHERE email_key = ?",
                            (key,)).fetchone()[0]
        if sent >= app.config.login_links_per_hour:
            return {}
        conn.execute("INSERT INTO login_requests (email_key, at) VALUES (?, ?)",
                     (key, iso(now)))
        member = find_by_email(conn, address)
        if member:
            token = secrets.token_urlsafe(32)
            expires = now + timedelta(days=app.config.login_link_days)
            conn.execute(
                "INSERT INTO login_links (token_hash, member_id, expires_at)"
                " VALUES (?, ?, ?)", (auth.token_hash(token), member.id, iso(expires)))
            app.mailer.queue(conn, member.email, "login",
                             {"name": member.name, "link": LINK_URL + token},
                             expires_at=expires)
    return {}


def log_in(request):
    token = _text(request.body, "token")
    app = request.app
    with app.db.transaction() as conn:
        now = app.clock.now()
        member = None
        if app.env.auth == "link":
            member = auth.member_for_link(conn, token, now)
        if member is None:
            raise ApiError("invalid_token",
                           "That link doesn't work any more. Please ask for a new one.")
        session = auth.create_session(conn, member.id, now, app.config.session_days)
    return {"session": session, "member_id": member.id, "organiser": member.organiser}


def log_out(request):
    with request.app.db.transaction() as conn:
        auth.end_session(conn, auth.bearer_token(request.headers))
    return {}


def log_out_everywhere(request):
    with request.app.db.transaction() as conn:
        auth.end_all_sessions(conn, request.member.id)
    return {}

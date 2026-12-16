"""Working out who is calling: emailed links and sessions, or a trusted header."""
import hashlib
import secrets
from datetime import timedelta

from . import clock, members, validate
from .errors import Refused

LINK = "https://club.example/login?token="


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


def _issue(app, table, member_id, days):
    app.db.run(f"DELETE FROM {table} WHERE expires_at <= ?", app.now())
    token = secrets.token_urlsafe(32)
    expires = clock.text(app.clock.now() + timedelta(days=days))
    app.db.run(f"INSERT INTO {table} (hash, member_id, expires_at) VALUES (?, ?, ?)",
               _hash(token), member_id, expires)
    return token


def request_link(app, data):
    """Email a login link. The caller learns nothing about who is a member."""
    address = data.get("email")
    if not isinstance(address, str):
        raise validate.invalid("An email address is needed.")
    if app.settings.auth == "header":
        return
    address = validate.normalise_email(address)
    if address is None:
        return
    key = validate.email_key(address)
    hour_ago = clock.text(app.clock.now() - timedelta(hours=1))
    app.db.run("DELETE FROM login_requests WHERE at <= ?", hour_ago)
    asked = app.db.one("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", key)[0]
    if asked >= app.settings.login_links_per_hour:
        return
    app.db.run("INSERT INTO login_requests (email_key, at) VALUES (?, ?)", key, app.now())
    member = members.find_active(app, address)
    if member:
        token = _issue(app, "login_tokens", member["id"], app.settings.login_link_days)
        subject, body = app.wording.render("login", {"name": member["name"], "link": LINK + token})
        app.mail.queue("login", member["email"], subject, body, member_id=member["id"])


def _holder(app, table, token):
    return app.db.one(
        f"SELECT members.* FROM {table} JOIN members ON members.id = member_id"
        f" WHERE hash = ? AND expires_at > ? AND active = 1", _hash(token), app.now())


def log_in(app, data):
    if app.settings.auth == "header":
        raise Refused("not_allowed", "Login links are turned off; use the club's sign-in.")
    token = data.get("token")
    member = _holder(app, "login_tokens", token) if isinstance(token, str) else None
    if member is None:
        raise Refused("invalid_token", "That link doesn't work any more. Ask for a new one.")
    session = _issue(app, "sessions", member["id"], app.settings.session_days)
    return {"session": session, "member_id": member["id"],
            "organiser": bool(member["organiser"])}


def _bearer(headers):
    scheme, _, token = (headers.get("Authorization") or "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""


def caller(app, headers):
    """The member making this call, or a 401."""
    member = None
    if app.settings.auth == "header":
        # http.server reads header bytes as latin-1; addresses arrive as UTF-8.
        raw = headers.get("X-Member-Email") or ""
        address = validate.normalise_email(raw.encode("latin-1").decode("utf-8", "replace"))
        if address:
            member = members.find_active(app, address)
    elif _bearer(headers):
        member = _holder(app, "sessions", _bearer(headers))
    if member is None:
        raise Refused("not_logged_in", "Please sign in.")
    return member


def log_out(app, headers, member, everywhere=False):
    if everywhere:
        app.db.run("DELETE FROM sessions WHERE member_id = ?", member["id"])
    else:
        app.db.run("DELETE FROM sessions WHERE hash = ?", _hash(_bearer(headers)))

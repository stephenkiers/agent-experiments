"""Emailed login links and sessions. Only hashes of tokens are stored."""
import hashlib
import secrets

from . import fields, mail
from .errors import Refused

LINK = "https://club.example/login?token="


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


def request_link(ctx, body):
    """The reply is the same whoever asks, so nobody can find out who is in the club."""
    key = fields.email_key(fields.text(body, "email", required=True, max_length=254))
    ctx.run("DELETE FROM login_requests WHERE at <= ?", ctx.now - 3600)
    recent = ctx.one("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", key)[0]
    if recent >= ctx.settings["login_links_per_hour"]:
        return
    ctx.run("INSERT INTO login_requests VALUES (?, ?)", key, ctx.now)
    member = ctx.one("SELECT * FROM members WHERE email_key = ? AND active", key)
    if member is None:
        return
    token = secrets.token_urlsafe(32)
    days = ctx.settings["login_link_days"]
    ctx.run("INSERT INTO login_tokens VALUES (?, ?, ?)",
            _hash(token), member["id"], ctx.now + days * 86400)
    mail.queue(ctx, "login", member["email"], member["id"],
               name=member["name"], link=LINK + token, days=days)


def _member_for(ctx, table, token):
    return ctx.one(
        f"SELECT m.* FROM {table} x JOIN members m ON m.id = x.member_id "
        "WHERE x.hash = ? AND x.expires_at > ? AND m.active", _hash(token), ctx.now)


def log_in(ctx, body):
    member = _member_for(ctx, "login_tokens", fields.text(body, "token", required=True))
    if member is None:
        raise Refused(401, "That link no longer works. Please ask for a new one.")
    session = secrets.token_urlsafe(32)
    ctx.run("INSERT INTO sessions VALUES (?, ?, ?)",
            _hash(session), member["id"], ctx.now + ctx.settings["session_days"] * 86400)
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def member_of_session(ctx, session):
    member = _member_for(ctx, "sessions", session) if session else None
    if member is None:
        raise Refused(401, "Please log in.")
    return member


def log_out(ctx, session):
    ctx.run("DELETE FROM sessions WHERE hash = ?", _hash(session))


def revoke_all(ctx, member_id):
    """End every session and stop every outstanding login link."""
    ctx.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    ctx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)

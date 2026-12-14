"""Logging in and out."""
import hashlib
import secrets

from . import fields, mail, notify
from .errors import Refused

LINK_LIFE = 7 * 24 * 3600
SESSION_LIFE = 90 * 24 * 3600
LINKS_PER_HOUR = 3
LINK_URL = "https://club.example/login?token="


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def request_link(ctx, address):
    """Deliberately says nothing about whether the address belongs to a member."""
    key = fields.email_key(fields.text(address, "An email address", limit=254))
    ctx.run("DELETE FROM login_requests WHERE email_key = ? AND at <= ?", key, ctx.now - 3600)
    recent = ctx.one("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", key)[0]
    if recent >= LINKS_PER_HOUR:
        return
    ctx.run("INSERT INTO login_requests (email_key, at) VALUES (?, ?)", key, ctx.now)
    member = ctx.one("SELECT * FROM members WHERE email_key = ? AND active", key)
    if member is None:
        return
    token = secrets.token_urlsafe(32)
    ctx.run("INSERT INTO login_tokens VALUES (?, ?, ?)",
            _hash(token), member["id"], ctx.now + LINK_LIFE)
    notify.send(ctx, "login", member, link=LINK_URL + token, expires_at=ctx.now + LINK_LIFE)


def log_in(ctx, token):
    member = None
    if isinstance(token, str):
        member = ctx.one(
            "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id"
            " WHERE t.token_hash = ? AND t.expires_at > ? AND m.active", _hash(token), ctx.now,
        )
    if member is None:
        raise Refused("That login link doesn't work any more. Please ask for a new one.", 401)
    session = secrets.token_urlsafe(32)
    ctx.run("INSERT INTO sessions VALUES (?, ?, ?)",
            _hash(session), member["id"], ctx.now + SESSION_LIFE)
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def member_for_session(ctx, session):
    member = ctx.one(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id"
        " WHERE s.token_hash = ? AND s.expires_at > ? AND m.active", _hash(session), ctx.now,
    )
    if member is None:
        raise Refused("Please log in.", 401)
    return member


def log_out(ctx, session):
    ctx.run("DELETE FROM sessions WHERE token_hash = ?", _hash(session))


def sign_out_everywhere(ctx, member_id):
    """Ends every session and cancels login links already sent."""
    ctx.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    cancel_links(ctx, member_id)


def cancel_links(ctx, member_id):
    ctx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
    mail.withdraw(ctx, "login", member_id=member_id)

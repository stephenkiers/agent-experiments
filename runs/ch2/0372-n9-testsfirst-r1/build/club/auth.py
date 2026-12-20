"""Login links and sessions. Only hashes of the secrets are kept."""
import datetime as dt
import hashlib
import secrets

from . import clock, fields
from .errors import Refused

LINK_URL = "https://club.example/login?token="
LINK_LIFE = dt.timedelta(days=7)
SESSION_LIFE = dt.timedelta(days=90)
LINKS_PER_HOUR = 3


def _hash(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def request_link(ctx, body):
    """The reply is the same whatever happens, so nobody learns who is a member."""
    key = fields.email_key(fields.text(body, "email", "your email address"))
    ctx.run("DELETE FROM login_requests WHERE at <= ?",
            clock.stamp(ctx.now - dt.timedelta(hours=1)))
    asked = ctx.one("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", key)[0]
    if asked >= LINKS_PER_HOUR:
        return {}
    ctx.run("INSERT INTO login_requests VALUES (?, ?)", key, clock.stamp(ctx.now))
    member = ctx.one("SELECT * FROM members WHERE email_key = ? AND active = 1", key)
    if member:
        token = secrets.token_urlsafe(24)
        ctx.run("INSERT INTO login_tokens VALUES (?, ?, ?)",
                _hash(token), member["id"], clock.stamp(ctx.now + LINK_LIFE))
        ctx.email(member, "login", link=LINK_URL + token)
    return {}


def log_in(ctx, body):
    token = fields.text(body, "token", "the token from your sign-in link")
    member = ctx.one(
        "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id"
        " WHERE t.token_hash = ? AND t.expires_at > ? AND m.active = 1",
        _hash(token), clock.stamp(ctx.now))
    if not member:
        raise Refused(401, "That sign-in link is no longer valid, so please ask for a new one.")
    session = secrets.token_urlsafe(32)
    ctx.run("INSERT INTO sessions VALUES (?, ?, ?)",
            _hash(session), member["id"], clock.stamp(ctx.now + SESSION_LIFE))
    return {"session": session, "member_id": member["id"],
            "organiser": bool(member["organiser"])}


def signed_in(ctx, session):
    member = session and ctx.one(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id"
        " WHERE s.token_hash = ? AND s.expires_at > ? AND m.active = 1",
        _hash(session), clock.stamp(ctx.now))
    if not member:
        raise Refused(401, "Please sign in first.")
    return member


def log_out(ctx, session):
    ctx.run("DELETE FROM sessions WHERE token_hash = ?", _hash(session))


def log_out_everywhere(ctx, member_id):
    ctx.run("DELETE FROM sessions WHERE member_id = ?", member_id)


def forget(ctx, member_id):
    """End a member's sessions and unused links."""
    log_out_everywhere(ctx, member_id)
    ctx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)


def tidy(ctx):
    for table in ("sessions", "login_tokens"):
        ctx.run(f"DELETE FROM {table} WHERE expires_at <= ?", clock.stamp(ctx.now))

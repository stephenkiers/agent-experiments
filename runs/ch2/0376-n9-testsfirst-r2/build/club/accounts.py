"""Logging in and out."""
import hashlib
import secrets

from . import fields
from .errors import Refused, bad
from .times import DAY, HOUR

LINK = "https://club.example/login?token="


def digest(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def request_link(ctx, body):
    """Always the same empty reply, so nobody can find out who is in the club."""
    value = body.get("email")
    if not isinstance(value, str):
        raise bad("email is needed.")
    key = "".join(value.split()).lower()[:254]
    ctx.run("DELETE FROM link_requests WHERE at<=?", ctx.now - HOUR)
    asked = ctx.one("SELECT COUNT(*) FROM link_requests WHERE email_key=?", key)[0]
    if asked >= ctx.config["login_links_per_hour"]:
        return {}
    ctx.run("INSERT INTO link_requests VALUES (?,?)", key, ctx.now)
    member = ctx.one("SELECT * FROM members WHERE email_key=? AND active=1", key)
    if member:
        token = secrets.token_urlsafe(32)
        ctx.run("INSERT INTO login_tokens VALUES (?,?,?)", digest(token), member["id"],
                ctx.now + ctx.config["login_link_days"] * DAY)
        ctx.tell("login", member, link=LINK + token)
    return {}


def _member_for(ctx, table, secret):
    return ctx.one(f"SELECT m.* FROM {table} t JOIN members m ON m.id=t.member_id "
                   "WHERE t.hash=? AND t.expires>? AND m.active=1", digest(secret), ctx.now)


def log_in(ctx, body):
    token = body.get("token")
    member = isinstance(token, str) and _member_for(ctx, "login_tokens", token)
    if not member:
        raise Refused("not_logged_in", "That login link has expired or is not valid. Ask for a new one.")
    session = secrets.token_urlsafe(32)
    ctx.run("INSERT INTO sessions VALUES (?,?,?)", digest(session), member["id"],
            ctx.now + ctx.config["session_days"] * DAY)
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def authenticate(ctx, authorization):
    scheme, _, session = (authorization or "").partition(" ")
    member = scheme.lower() == "bearer" and _member_for(ctx, "sessions", session.strip())
    if not member:
        raise Refused("not_logged_in", "Please log in.")
    ctx.user = member
    return digest(session.strip())


def log_out(ctx, session_hash):
    ctx.run("DELETE FROM sessions WHERE hash=?", session_hash)
    return {}


def log_out_everywhere(ctx):
    ctx.run("DELETE FROM sessions WHERE member_id=?", ctx.user["id"])
    return {}


def forget_logins(ctx, member_id):
    ctx.run("DELETE FROM sessions WHERE member_id=?", member_id)
    ctx.run("DELETE FROM login_tokens WHERE member_id=?", member_id)

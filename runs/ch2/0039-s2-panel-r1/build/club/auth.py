"""Login links and sessions. Only hashes of tokens are stored."""
import hashlib
import secrets
from datetime import timedelta
from urllib.parse import quote

from . import clock, mail, members, validate
from .errors import Refused


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def request_link(ctx, body):
    """Behaves the same to the caller whether or not the address is a member's."""
    address = validate.email(body)
    key = validate.email_key(address)
    hour_ago = clock.iso(ctx.time - timedelta(hours=1))
    ctx.run("DELETE FROM login_requests WHERE at <= ?", hour_ago)
    asked = ctx.one("SELECT count(*) AS n FROM login_requests WHERE email_key = ?", key)["n"]
    if asked >= ctx.settings["login_links_per_hour"]:
        return
    ctx.run("INSERT INTO login_requests (email_key, at) VALUES (?, ?)", key, ctx.now)
    member = members.by_email(ctx, address)
    if not member or not member["active"]:
        return
    token = secrets.token_urlsafe(32)
    days = ctx.settings["login_link_days"]
    expires = clock.iso(ctx.time + timedelta(days=days))
    ctx.run("INSERT INTO login_tokens (hash, member_id, expires_at) VALUES (?, ?, ?)",
            _hash(token), member["id"], expires)
    base = ctx.settings["login_url"]
    link = f"{base}{'&' if '?' in base else '?'}token={quote(token)}"
    mail.queue(ctx, "login", member, {"link": link, "days": days}, expires_at=expires)


def _holder(ctx, table, token):
    return ctx.one(
        f"SELECT members.* FROM {table} JOIN members ON members.id = {table}.member_id"
        f" WHERE {table}.hash = ? AND {table}.expires_at > ? AND members.active = 1",
        _hash(token), ctx.now)


def log_in(ctx, body):
    token = body.get("token")
    member = _holder(ctx, "login_tokens", token) if isinstance(token, str) else None
    if not member:
        raise Refused(401, "that login link is not valid or has expired; please ask for a new one")
    session = secrets.token_urlsafe(32)
    expires = clock.iso(ctx.time + timedelta(days=ctx.settings["session_days"]))
    ctx.run("INSERT INTO sessions (hash, member_id, expires_at) VALUES (?, ?, ?)",
            _hash(session), member["id"], expires)
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def who(ctx, header):
    scheme, _, session = (header or "").partition(" ")
    member = None
    if scheme.lower() == "bearer" and session.strip():
        member = _holder(ctx, "sessions", session.strip())
    if not member:
        raise Refused(401, "please log in")
    return member


def log_out(ctx, header, member, everywhere):
    if everywhere:
        # For a lost phone: end every session and cancel every emailed link.
        ctx.run("DELETE FROM sessions WHERE member_id = ?", member["id"])
        ctx.run("DELETE FROM login_tokens WHERE member_id = ?", member["id"])
    else:
        ctx.run("DELETE FROM sessions WHERE hash = ?", _hash(header.partition(" ")[2].strip()))

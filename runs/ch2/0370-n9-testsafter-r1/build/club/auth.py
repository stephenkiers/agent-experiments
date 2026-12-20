"""Login links and sessions. Only hashes of tokens are stored."""
import hashlib
import secrets
from datetime import timedelta

from . import checks, mail, members, times
from .errors import Refused

LINK_LASTS = timedelta(days=7)
SESSION_LASTS = timedelta(days=90)
LINKS_PER_HOUR = 3
LINK = "https://club.example/login?token="


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def request_link(ctx, address):
    """Says nothing about whether the address belongs to a member."""
    if not isinstance(address, str):
        raise Refused(400, "Please give your email address.")
    address = checks.clean_email(address)
    if address is None:
        return
    key = checks.email_key(address)
    ctx.run("DELETE FROM login_requests WHERE at <= ?",
            times.store(ctx.now - timedelta(hours=1)))
    if ctx.one("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", key)[0] >= LINKS_PER_HOUR:
        return
    ctx.run("INSERT INTO login_requests (email_key, at) VALUES (?, ?)", key, times.store(ctx.now))
    member = members.by_email(ctx, address)
    if member is None or not member["active"]:
        return
    token = secrets.token_urlsafe(32)
    ctx.run("INSERT INTO login_tokens (token_hash, member_id, expires_at) VALUES (?, ?, ?)",
            _hash(token), member["id"], times.store(ctx.now + LINK_LASTS))
    mail.queue(ctx, "login", member["email"],
               {"member_name": member["name"], "link": LINK + token}, member_id=member["id"])


def _member_for(ctx, table, token):
    return ctx.one(
        f"""SELECT m.* FROM {table} t JOIN members m ON m.id = t.member_id
            WHERE t.token_hash = ? AND t.expires_at > ? AND m.active = 1""",
        _hash(token), times.store(ctx.now))


def log_in(ctx, token):
    member = _member_for(ctx, "login_tokens", token) if isinstance(token, str) else None
    if member is None:
        raise Refused(401, "That login link doesn't work any more. Please ask for a new one.")
    session = secrets.token_urlsafe(32)
    ctx.run("INSERT INTO sessions (token_hash, member_id, expires_at) VALUES (?, ?, ?)",
            _hash(session), member["id"], times.store(ctx.now + SESSION_LASTS))
    return {"session": session, "member_id": member["id"],
            "organiser": bool(member["organiser"])}


def signed_in(ctx, session):
    member = _member_for(ctx, "sessions", session) if session else None
    if member is None:
        raise Refused(401, "Please log in to carry on.")
    return member


def log_out(ctx, session):
    ctx.run("DELETE FROM sessions WHERE token_hash = ?", _hash(session))


def log_out_everywhere(ctx, member_id):
    ctx.run("DELETE FROM sessions WHERE member_id = ?", member_id)

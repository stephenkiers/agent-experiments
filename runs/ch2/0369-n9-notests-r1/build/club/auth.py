"""Emailed sign-in links and sessions. Only hashes of secrets are stored."""
import hashlib
import secrets

from . import notices
from .errors import Refused
from .members import email_key, valid_email, clean_email

LINK = "https://club.example/login?token="
LINK_DAYS = 7
SESSION_DAYS = 90
LINKS_PER_HOUR = 3


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def request_link(ctx, address):
    """Send a link if the address is a member's. The caller is told nothing."""
    if not valid_email(clean_email(address)):
        return
    key = email_key(address)
    ctx.run("DELETE FROM login_requests WHERE at<=?", ctx.later(hours=-1))
    if ctx.one("SELECT COUNT(*) FROM login_requests WHERE email_key=?", key)[0] >= LINKS_PER_HOUR:
        return
    ctx.run("INSERT INTO login_requests VALUES (?,?)", key, ctx.now)
    member = ctx.one("SELECT * FROM members WHERE email_key=? AND active=1", key)
    if member:
        token = secrets.token_urlsafe(32)
        ctx.run("INSERT INTO login_tokens VALUES (?,?,?)",
                _hash(token), member["id"], ctx.later(days=LINK_DAYS))
        notices.queue(ctx, "login", member["email"],
                      {"member_name": member["name"], "link": LINK + token},
                      member_id=member["id"])


def log_in(ctx, token):
    member = ctx.one(
        "SELECT m.* FROM login_tokens t JOIN members m ON m.id=t.member_id"
        " WHERE t.hash=? AND t.expires_at>? AND m.active=1", _hash(token), ctx.now)
    if not member:
        raise Refused(401, "That sign-in link doesn't work or has run out. Please ask for a new one.")
    session = secrets.token_urlsafe(32)
    ctx.run("INSERT INTO sessions VALUES (?,?,?)",
            _hash(session), member["id"], ctx.later(days=SESSION_DAYS))
    return {"session": session, "member_id": member["id"],
            "organiser": bool(member["organiser"])}


def member_for(ctx, session):
    member = ctx.one(
        "SELECT m.* FROM sessions s JOIN members m ON m.id=s.member_id"
        " WHERE s.hash=? AND s.expires_at>? AND m.active=1", _hash(session), ctx.now)
    if not member:
        raise Refused(401, "Please sign in to carry on.")
    return member


def log_out(ctx, session):
    ctx.run("DELETE FROM sessions WHERE hash=?", _hash(session))


def log_out_everywhere(ctx, member_id):
    ctx.run("DELETE FROM sessions WHERE member_id=?", member_id)

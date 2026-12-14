"""Login links and sessions. Only hashes of the secrets are stored."""
import hashlib
import secrets

from . import validate
from .errors import Unauthorised

LINK = "https://club.example/login?token="


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def request_link(ctx, address):
    """Behaves the same to the caller whether or not the address is a member's."""
    key = validate.email_key(validate.email(address))
    ctx.run("DELETE FROM link_requests WHERE at <= ?", ctx.now - 3600)
    recent = ctx.one("SELECT COUNT(*) FROM link_requests WHERE email_key = ?", key)[0]
    if recent >= ctx.config["login_links_per_hour"]:
        return
    ctx.run("INSERT INTO link_requests VALUES (?, ?)", key, ctx.now)
    member = ctx.one("SELECT * FROM members WHERE email_key = ? AND active = 1", key)
    if member:
        token = secrets.token_urlsafe(32)
        days = ctx.config["login_link_days"]
        ctx.run("INSERT INTO login_tokens VALUES (?, ?, ?)",
                _hash(token), member["id"], ctx.now + days * 86400)
        ctx.mail("login", member["id"], link=LINK + token, days=days)


def log_in(ctx, token):
    row = None
    if isinstance(token, str):
        row = ctx.one(
            "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id "
            "WHERE t.hash = ? AND t.expires > ? AND m.active = 1", _hash(token), ctx.now)
    if not row:
        raise Unauthorised("That login link does not work any more. Please ask for a new one.")
    session = secrets.token_urlsafe(32)
    ctx.run("INSERT INTO sessions VALUES (?, ?, ?)",
            _hash(session), row["id"], ctx.now + ctx.config["session_days"] * 86400)
    return {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}


def member_for(ctx, session):
    row = ctx.one(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
        "WHERE s.hash = ? AND s.expires > ? AND m.active = 1", _hash(session), ctx.now)
    if not row:
        raise Unauthorised("Please log in.")
    return row


def log_out(ctx, session):
    ctx.run("DELETE FROM sessions WHERE hash = ?", _hash(session))


def log_out_everywhere(ctx, member_id):
    """Also stops emailed links, which a lost phone would still hold."""
    ctx.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    ctx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
    ctx.drop_mail(member_id, kinds=["login"])

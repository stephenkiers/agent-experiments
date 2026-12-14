"""Login by emailed link, and sessions."""
import hashlib
import secrets

from .errors import Refused
from .mail import SITE
from .text import clean_email, email_key


def _hash(token):
    # Only hashes are stored, so a copy of the database logs nobody in.
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


def request_link(ctx, mailer, body):
    """Always the same reply, so nobody can find out who is in the club."""
    address = body.get("email")
    if not isinstance(address, str):
        raise Refused("bad_request", "email is needed.")
    address = clean_email(address)
    if address is None:
        return {}
    key = email_key(address)
    ctx.run("DELETE FROM login_requests WHERE at <= ?", ctx.now - 3600)
    recent = ctx.one("SELECT COUNT(*) AS n FROM login_requests WHERE email_key = ?", key)["n"]
    if recent >= ctx.config.login_links_per_hour:
        return {}
    # Counted whether or not the address is a member's.
    ctx.run("INSERT INTO login_requests VALUES (?, ?)", key, ctx.now)
    member = ctx.one("SELECT * FROM members WHERE email_key = ? AND active = 1", key)
    if member:
        token = secrets.token_urlsafe(32)
        ctx.run("INSERT INTO login_links VALUES (?, ?, ?)",
                _hash(token), member["id"], ctx.now + ctx.config.login_link_days * 86400)
        mailer.queue(ctx, "login", member["email"],
                     {"name": member["name"], "link": f"{SITE}/login?token={token}"},
                     member_id=member["id"])
    return {}


def log_in(ctx, body):
    """A link can be used more than once until it expires."""
    token = body.get("token")
    if not isinstance(token, str):
        raise Refused("bad_request", "token is needed.")
    member = ctx.one(
        "SELECT m.* FROM login_links l JOIN members m ON m.id = l.member_id"
        " WHERE l.token_hash = ? AND l.expires_at > ? AND m.active = 1", _hash(token), ctx.now)
    if member is None:
        raise Refused("not_logged_in", "That link has expired or is not valid. Ask for a new one.")
    session = secrets.token_urlsafe(32)
    ctx.run("INSERT INTO sessions VALUES (?, ?, ?)",
            _hash(session), member["id"], ctx.now + ctx.config.session_days * 86400)
    return {"session": session, "member_id": member["id"],
            "organiser": bool(member["organiser"])}


def member_for(ctx, session):
    member = session and ctx.one(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id"
        " WHERE s.token_hash = ? AND s.expires_at > ? AND m.active = 1", _hash(session), ctx.now)
    if not member:
        raise Refused("not_logged_in", "Please log in.")
    return member


def log_out(ctx, session):
    ctx.run("DELETE FROM sessions WHERE token_hash = ?", _hash(session))
    return {}


def log_out_everywhere(ctx, member):
    ctx.run("DELETE FROM sessions WHERE member_id = ?", member["id"])
    return {}

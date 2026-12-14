"""Logging in by emailed link, and the sessions that follow."""
import hashlib
import secrets

from . import mail, validate
from .errors import Refused

LINK_LIFETIME = 7 * 24 * 60 * 60
SESSION_LIFETIME = 90 * 24 * 60 * 60
LINKS_PER_HOUR = 3  # per address, member or not


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def _issue(ctx, kind, member_id, lifetime):
    secret = secrets.token_urlsafe(32)
    ctx.db.execute(
        "INSERT INTO credentials (hash, kind, member_id, expires) VALUES (?, ?, ?, ?)",
        (_hash(secret), kind, member_id, ctx.now + lifetime),
    )
    return secret


def request_link(ctx, body):
    address = validate.email(body.get("email"))
    # The same reply whatever happens, so this cannot be used to find out who is a member.
    reply = {"message": "If that address belongs to a member, a login link is on its way. "
                        "No more than 3 are sent in an hour, and each works for 7 days."}
    ctx.db.execute("DELETE FROM login_requests WHERE at <= ?", (ctx.now - 3600,))
    recent = ctx.db.execute(
        "SELECT COUNT(*) FROM login_requests WHERE email = ? AND at <= ?", (address, ctx.now)
    ).fetchone()[0]
    if recent >= LINKS_PER_HOUR:
        return reply
    ctx.db.execute("INSERT INTO login_requests (email, at) VALUES (?, ?)", (address, ctx.now))
    ctx.db.execute("DELETE FROM credentials WHERE expires <= ?", (ctx.now,))
    member = ctx.db.execute(
        "SELECT * FROM members WHERE email = ? AND removed = 0", (address,)
    ).fetchone()
    if member:
        token = _issue(ctx, "login", member["id"], LINK_LIFETIME)
        url = ctx.settings.login_url
        separator = "&" if "?" in url else "?"
        mail.send(ctx, member, "login", f"{url}{separator}token={token}",
                  "If you did not ask for it, you can ignore this email.")
    return reply


def _lookup(ctx, kind, secret):
    """The member a live credential belongs to, or None."""
    return ctx.db.execute(
        "SELECT members.* FROM credentials JOIN members ON members.id = credentials.member_id "
        "WHERE hash = ? AND kind = ? AND expires > ? AND removed = 0",
        (_hash(secret), kind, ctx.now),
    ).fetchone()


def log_in(ctx, body):
    token = body.get("token")
    member = _lookup(ctx, "login", token) if isinstance(token, str) else None
    if not member:
        raise Refused(401, "That login link is not valid. It may be out of date.")
    session = _issue(ctx, "session", member["id"], SESSION_LIFETIME)
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def member_for_session(ctx, session):
    """Who is calling. Looked up inside the caller's transaction, so that removing
    a member takes effect before anything else they try to do."""
    member = _lookup(ctx, "session", session) if session else None
    if not member:
        raise Refused(401, "Please log in")
    return member


def log_out(ctx, session):
    ctx.db.execute("DELETE FROM credentials WHERE hash = ?", (_hash(session),))
    return {}


def end_all_logins(ctx, member_id):
    """Every session and every unexpired login link."""
    ctx.db.execute("DELETE FROM credentials WHERE member_id = ?", (member_id,))

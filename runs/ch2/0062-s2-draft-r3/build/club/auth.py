"""Emailed login links and sessions."""
import hashlib
import secrets

from . import mail
from .clock import DAY, HOUR
from .errors import Refused
from .members import normalise_email

LINK_LIFETIME = 7 * DAY
SESSION_LIFETIME = 90 * DAY
LINKS_PER_HOUR = 3


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def _issue(ctx, kind, member_id, lifetime):
    secret = secrets.token_urlsafe(32)
    ctx.db.execute(
        "INSERT INTO credentials VALUES (?, ?, ?, ?)",
        (_hash(secret), kind, member_id, ctx.now + lifetime),
    )
    return secret


def _member_for(ctx, kind, secret):
    if not isinstance(secret, str):
        return None
    return ctx.db.execute(
        "SELECT m.* FROM credentials c JOIN members m ON m.id = c.member_id "
        "WHERE c.hash = ? AND c.kind = ? AND c.expires_at > ? AND m.active = 1",
        (_hash(secret), kind, ctx.now),
    ).fetchone()


def request_link(ctx, email):
    """Send a login link. Says nothing about whether the address is a member's."""
    email = normalise_email(email)
    if not email:
        raise Refused("Please give a valid email address.")
    ctx.db.execute("DELETE FROM login_requests WHERE at <= ?", (ctx.now - HOUR,))
    recent = ctx.db.execute(
        "SELECT COUNT(*) FROM login_requests WHERE email = ?", (email,)
    ).fetchone()[0]
    if recent >= LINKS_PER_HOUR:
        return
    ctx.db.execute("INSERT INTO login_requests VALUES (?, ?)", (email, ctx.now))

    member = ctx.db.execute(
        "SELECT * FROM members WHERE email = ? AND active = 1", (email,)
    ).fetchone()
    if member is None:
        return
    token = _issue(ctx, "link", member["id"], LINK_LIFETIME)
    mail.send(
        ctx,
        email,
        "your login link",
        f"Hello {member['name']},\n\nUse this link to log in. It works for seven days.\n\n"
        f"https://club.example/login?token={token}",
        "login",
    )


def log_in(ctx, token):
    member = _member_for(ctx, "link", token)
    if member is None:
        raise Refused("That login link is not valid or has expired. Please ask for a new one.", 401)
    return {
        "session": _issue(ctx, "session", member["id"], SESSION_LIFETIME),
        "member_id": member["id"],
        "organiser": bool(member["organiser"]),
    }


def member_for_session(ctx, session):
    member = _member_for(ctx, "session", session)
    if member is None:
        raise Refused("Please log in.", 401)
    return member

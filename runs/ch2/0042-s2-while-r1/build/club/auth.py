"""Login links and sessions."""
import hashlib
import secrets
from datetime import timedelta

from . import clock, messages, validate
from .errors import Refused

LOGIN_LINK_LIFE = timedelta(days=7)  # may be used more than once
SESSION_LIFE = timedelta(days=90)


def _hash(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def _issue(ctx, conn, kind, member_id, life):
    secret = secrets.token_urlsafe(32)
    now = ctx.clock.now()
    conn.execute("DELETE FROM credentials WHERE expires <= ?", (clock.format(now),))
    conn.execute("INSERT INTO credentials VALUES (?, ?, ?, ?)",
                 (_hash(secret), kind, member_id, clock.format(now + life)))
    return secret


def _holder(ctx, conn, kind, secret):
    return conn.execute(
        "SELECT members.* FROM credentials JOIN members ON members.id = member_id "
        "WHERE hash = ? AND kind = ? AND expires > ? AND active",
        (_hash(secret), kind, clock.format(ctx.clock.now()))).fetchone()


def request_link(ctx, conn, body):
    address = validate.email(body)
    member = conn.execute("SELECT * FROM members WHERE email_key = ? AND active",
                          (validate.email_key(address),)).fetchone()
    # The reply is the same either way, so it doesn't reveal who is a member.
    if member:
        token = _issue(ctx, conn, "login", member["id"], LOGIN_LINK_LIFE)
        messages.login(ctx, conn, member, token)
    return 200, {}


def log_in(ctx, conn, body):
    member = _holder(ctx, conn, "login", validate.text(body, "token"))
    if not member:
        raise Refused("that login link is not valid or has expired", 401)
    return 200, {"session": _issue(ctx, conn, "session", member["id"], SESSION_LIFE),
                 "member_id": member["id"], "organiser": bool(member["organiser"])}


def member_for(ctx, conn, authorization):
    """The member named by an `Authorization: Bearer <session>` header."""
    scheme, _, secret = (authorization or "").partition(" ")
    member = _holder(ctx, conn, "session", secret.strip()) if scheme == "Bearer" else None
    if not member:
        raise Refused("please log in", 401)
    return member

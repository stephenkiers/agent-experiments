"""Login by emailed link."""
import hashlib
import secrets
from datetime import timedelta

from . import clock, validate
from .errors import Refused

LINK_LIFE = timedelta(days=7)  # a link can be used more than once
SESSION_LIFE = timedelta(days=90)


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def _issue(ctx, kind, member_id, life):
    secret = secrets.token_urlsafe(32)
    ctx.db.execute("DELETE FROM tokens WHERE expires_at <= ?", (clock.stamp(ctx.now),))
    ctx.db.execute("INSERT INTO tokens VALUES (?, ?, ?, ?)",
                   (_hash(secret), kind, member_id, clock.stamp(ctx.now + life)))
    return secret


def _holder(ctx, kind, secret):
    return ctx.db.execute(
        "SELECT m.* FROM tokens t JOIN members m ON m.id = t.member_id "
        "WHERE t.hash = ? AND t.kind = ? AND t.expires_at > ? AND m.active",
        (_hash(secret), kind, clock.stamp(ctx.now))).fetchone()


def request_link(ctx):
    address = validate.email(ctx.body.get("email"))
    member = ctx.db.execute("SELECT * FROM members WHERE email = ? AND active",
                            (address,)).fetchone()
    # The same reply either way, so nobody can find out who is a member.
    if member:
        ctx.mailer.login_link(member, _issue(ctx, "link", member["id"], LINK_LIFE))
    return 200, {}


def login(ctx):
    token = ctx.body.get("token")
    member = _holder(ctx, "link", token) if isinstance(token, str) else None
    if member is None:
        raise Refused(401, "that link is not valid or has expired; ask for a new one")
    session = _issue(ctx, "session", member["id"], SESSION_LIFE)
    return 200, {"session": session, "member_id": member["id"],
                 "organiser": bool(member["organiser"])}


def session_member(ctx, header):
    scheme, _, secret = (header or "").partition(" ")
    member = _holder(ctx, "session", secret.strip()) if scheme == "Bearer" else None
    if member is None:
        raise Refused(401, "please log in")
    return member

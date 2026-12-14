"""Login links and sessions."""

import hashlib
import secrets
from datetime import timedelta

from . import clock, members, messages, validate
from .errors import Refused

LINK_DAYS = 7
SESSION_DAYS = 90


def request_link(work, body):
    """Email a login link to a member.  For anyone else, silently do nothing."""
    _, key = validate.email(body.get("email"))
    member = members.by_email(work, key)
    if member is not None and member["active"]:
        token = _issue(work, "login", member["id"], LINK_DAYS)
        messages.login_link(work, member, token, LINK_DAYS)


def log_in(work, body):
    """Exchange a link's token, which can be used again, for a session."""
    member = _holder(work, "login", body.get("token"))
    if member is None:
        raise Refused(401, "That login link is not valid or has expired; ask for a new one")
    return {"session": _issue(work, "session", member["id"], SESSION_DAYS),
            "member_id": member["id"], "organiser": bool(member["organiser"])}


def member_for(work, authorization):
    """The member an Authorization header belongs to."""
    scheme, _, secret = (authorization or "").partition(" ")
    member = _holder(work, "session", secret.strip()) if scheme.lower() == "bearer" else None
    if member is None:
        raise Refused(401, "Please log in")
    return member


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def _issue(work, kind, member_id, days):
    secret = secrets.token_urlsafe(32)
    work.run("INSERT INTO tokens (hash, kind, member_id, expires_at) VALUES (?, ?, ?, ?)",
             _hash(secret), kind, member_id, clock.stored(work.now + timedelta(days=days)))
    return secret


def _holder(work, kind, secret):
    if not isinstance(secret, str) or not secret:
        return None
    return work.one(
        "SELECT m.* FROM tokens k JOIN members m ON m.id = k.member_id "
        "WHERE k.hash = ? AND k.kind = ? AND k.expires_at > ? AND m.active",
        _hash(secret), kind, clock.stored(work.now))

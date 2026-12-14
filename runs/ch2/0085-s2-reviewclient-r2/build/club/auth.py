"""Email login links and sessions.

Call inside a transaction (`conn`). Besides the Refused errors listed, each
function can raise ClockError, OSError and sqlite3.Error.
"""

from __future__ import annotations

import hashlib
import secrets
import sqlite3
from datetime import timedelta
from typing import Optional

from . import fields
from .context import Club
from .errors import Refused
from .models import Json, MailKind, Member
from .store import auth as store
from .store import members as member_store

TOKEN_BYTES = 32
LOGIN_LIMIT_WINDOW = timedelta(hours=1)
SAME_REPLY: Json = {"message": "If that address belongs to a member, a login link is on its way."}


def request_link(club: Club, conn: sqlite3.Connection, body: Json) -> Json:
    """Email a link to a member. The reply never reveals who is a member.

    Raises Refused (400) if no email address is given.
    """
    address = fields.email(body)
    key = address.lower()
    settings, now = club.settings(), club.now()
    if store.count_requests(conn, key, now - LOGIN_LIMIT_WINDOW) >= settings.login_links_per_hour:
        return SAME_REPLY
    store.add_request(conn, key, now)
    member = member_store.by_email(conn, address)
    if member and member.active:
        token = secrets.token_urlsafe(TOKEN_BYTES)
        store.add_login(conn, _hash(token), member.id,
                        now + timedelta(days=settings.login_link_days))
        club.mailer.queue(conn, MailKind.LOGIN, member, {
            "link": f"{settings.site_url}/login?token={token}",
            "days": settings.login_link_days,
        })
    return SAME_REPLY


def log_in(club: Club, conn: sqlite3.Connection, body: Json) -> Json:
    """Exchange a link's token for a session. Links work repeatedly until they expire.

    Raises Refused (401) for a link that is unknown, expired or a removed member's.
    """
    token = body.get("token")
    member = (store.login_member(conn, _hash(token), club.now())
              if isinstance(token, str) else None)
    if member is None:
        raise Refused(401, "That login link does not work or has expired. Please ask for a new one.")
    session = secrets.token_urlsafe(TOKEN_BYTES)
    expires = club.now() + timedelta(days=club.settings().session_days)
    store.add_session(conn, _hash(session), member.id, expires)
    return {"session": session, "member_id": member.id, "organiser": member.organiser}


def authenticate(club: Club, conn: sqlite3.Connection, header: Optional[str]) -> Member:
    """The member holding the session in an Authorization header. Raises Refused (401)."""
    token = _bearer_token(header)
    member = store.session_member(conn, _hash(token), club.now()) if token else None
    if member is None:
        raise Refused(401, "Please log in.")
    return member


def log_out(conn: sqlite3.Connection, member: Member, header: Optional[str], body: Json) -> None:
    """End this session, or with `everywhere` all sessions and login links.

    `member` must already be authenticated by `header`. Raises Refused (400).
    """
    if fields.flag(body, "everywhere"):
        store.end_everything(conn, member.id)
    else:
        store.end_session(conn, _hash(_bearer_token(header)))


def _bearer_token(header: Optional[str]) -> str:
    """The token in 'Bearer <token>', or an empty string."""
    scheme, _, token = (header or "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()

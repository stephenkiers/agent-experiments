"""Logging in by emailed link. Only hashes of tokens and sessions are stored.

Every function runs in the caller's transaction and may raise sqlite3.Error.
"""

from __future__ import annotations

import hashlib
import secrets

from . import limits, mail, validate
from .context import Work
from .errors import unauthorised
from .models import Json, MailKind, Member
from .requests import LinkRequest, LoginRequest, LogoutRequest


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def _session_of(authorization: str) -> str:
    """The session in an "Authorization: Bearer ..." header, or ""."""
    scheme, _, session = authorization.partition(" ")
    return session.strip() if scheme.lower() == "bearer" else ""


def request_link(work: Work, request: LinkRequest) -> None:
    """Email a login link. Does nothing visible for strangers or when over the limit,
    so the reply never shows who is a member."""
    key = validate.email_key(request.email)
    work.store.forget_login_requests(work.now - limits.SECONDS_PER_HOUR, limits.MAX_LOGIN_REQUESTS)
    if work.store.login_request_count(key) >= work.config.login_links_per_hour:
        return
    work.store.add_login_request(key, work.now)
    member = work.store.member_by_key(key)
    if member is None or not member.active:
        return
    token = secrets.token_urlsafe(limits.TOKEN_BYTES)
    days = work.config.login_link_days
    work.store.add_token(_hash(token), member.id, work.now + days * limits.SECONDS_PER_DAY, work.now)
    values = {"name": member.name, "link": work.config.link(f"login?token={token}"), "days": str(days)}
    mail.queue(work.store, MailKind.LOGIN, member.email, values, member_id=member.id, now=work.now,
               expires_at=work.now + work.config.mail_retry_hours * limits.SECONDS_PER_HOUR)


def log_in(work: Work, request: LoginRequest) -> Json:
    """Exchange a link's token for a session. Raises Refused 401."""
    member = None
    if request.token is not None:
        member = work.store.member_for_token(_hash(request.token), work.now)
    if member is None:
        raise unauthorised("That login link doesn't work or has expired. Please ask for a new one.")
    session = secrets.token_urlsafe(limits.TOKEN_BYTES)
    expires_at = work.now + work.config.session_days * limits.SECONDS_PER_DAY
    work.store.add_session(_hash(session), member.id, expires_at, work.now, limits.MAX_SESSIONS_PER_MEMBER)
    return {"session": session, "member_id": member.id, "organiser": member.organiser}


def member_for(work: Work, authorization: str) -> Member:
    """Who is calling. Raises Refused 401."""
    session = _session_of(authorization)
    member = work.store.member_for_session(_hash(session), work.now) if session else None
    if member is None:
        raise unauthorised("Please log in.")
    return member


def log_out(work: Work, member: Member, authorization: str, request: LogoutRequest) -> None:
    """End this session, or with `everywhere` all sessions and login links."""
    if request.everywhere:
        work.store.delete_logins(member.id)
    else:
        work.store.delete_session(_hash(_session_of(authorization)))

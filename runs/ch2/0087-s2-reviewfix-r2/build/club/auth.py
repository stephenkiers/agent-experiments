"""Logging in by emailed link.

Only hashes of tokens and session keys are ever stored, so a copy of the
database cannot log anyone in. A login token is made as its email is sent
(see mail.py) and never written down.

All functions run inside the caller's transaction and can raise sqlite3.Error.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import secrets

from . import notices
from .context import Context
from .errors import NotLoggedIn
from .inputs import LinkRequest, LogIn, LogOut, email_key
from .limits import MAX_SECRET_LENGTH, MAX_STRANGER_LOGIN_REQUESTS, SECRET_BYTES
from .models import MailKind, Member


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def request_link(ctx: Context, request: LinkRequest) -> None:
    """Queue a login link if the address is a member's and not over its limit.

    Says nothing either way, so it reveals nothing about who is a member.
    """
    key = email_key(request.email)
    ctx.store.forget_login_requests(ctx.now - dt.timedelta(hours=1))
    if ctx.store.login_requests(key) >= ctx.config.login_links_per_hour:
        return
    member = ctx.store.member_by_key(key)
    current = member is not None and member.active
    if current or ctx.store.all_login_requests() < MAX_STRANGER_LOGIN_REQUESTS:
        ctx.store.add_login_request(key, ctx.now)
    if member is not None and current:
        days = ctx.config.login_link_days
        notices.queue(ctx, MailKind.LOGIN, member,
                      expires_at=ctx.now + dt.timedelta(days=days), days=str(days))


def new_link(ctx: Context, member_id: int, expires_at: dt.datetime) -> str:
    """Make a login token for a member and return the link holding it."""
    token = secrets.token_urlsafe(SECRET_BYTES)
    ctx.store.add_login_token(_hash(token), member_id, expires_at)
    return f"{ctx.config.site_url}/login?token={token}"


def log_in(ctx: Context, request: LogIn) -> dict[str, object]:
    """Exchange a login link's token for a session.

    Raises NotLoggedIn if the token is unknown, expired or a removed member's.
    """
    member = ctx.store.token_member(_hash(request.token), ctx.now)
    if not member:
        raise NotLoggedIn(
            "That login link is not valid or has expired. Please ask for a new one.")
    session = secrets.token_urlsafe(SECRET_BYTES)
    ctx.store.add_session(
        _hash(session), member.id, ctx.now + dt.timedelta(days=ctx.config.session_days))
    ctx.store.update_member(member.id, {"verified": True})
    return {"session": session, "member_id": member.id, "organiser": member.organiser}


def member_for(ctx: Context, session: str) -> Member:
    """Who holds this session. Raises NotLoggedIn."""
    member = None
    if 0 < len(session) <= MAX_SECRET_LENGTH:
        member = ctx.store.session_member(_hash(session), ctx.now)
    if not member:
        raise NotLoggedIn("Please log in.")
    return member


def log_out(ctx: Context, member: Member, session: str, request: LogOut) -> None:
    """End this session, or with `everywhere` all sessions and login links.
    `session` must be the member's own. Can raise sqlite3.Error."""
    if request.everywhere:
        forget(ctx, member.id)
    else:
        ctx.store.delete_session(_hash(session))


def forget(ctx: Context, member_id: int) -> None:
    """Sign a member out everywhere and cancel their login links."""
    ctx.store.delete_secrets(member_id)

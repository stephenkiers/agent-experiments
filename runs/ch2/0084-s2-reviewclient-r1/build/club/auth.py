"""Emailed login links and sessions. Only hashes of tokens are kept."""

from __future__ import annotations

import hashlib
import secrets

from . import limits, mail, validate
from .app import Unit
from .errors import Refused
from .models import MailKind, Member


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def request_link(unit: Unit, email: object) -> None:
    """Queue a login link if this is a current member. Says nothing either way.

    Does nothing more once an address has had its hourly allowance. Raises Refused (400)
    if `email` is not an email address, and sqlite3.Error.
    """
    key = validate.email_key(validate.email(email))
    since = unit.iso_from_now(hours=-limits.LOGIN_RATE_WINDOW_HOURS)
    # Counted for every address, member or not, so the limit gives nothing away.
    if unit.store.count_login_requests(key, since) >= unit.settings.login_links_per_hour:
        return
    unit.store.add_login_request(key, unit.now_iso())
    member = unit.store.member_by_email(key)
    if not member or not member.active:
        return
    token = secrets.token_urlsafe(limits.LOGIN_TOKEN_BYTES)
    days = unit.settings.login_link_days
    expires = unit.iso_from_now(days=days)
    unit.store.add_login_token(_hash(token), member.id, expires)
    mail.queue(unit, member.email, MailKind.LOGIN, {
        "name": member.name, "days": str(days),
        "link": f"{unit.settings.login_url}?token={token}",
    }, reply_to=[unit.settings.club_contact], expires_at=expires)


def log_in(unit: Unit, token: object) -> dict[str, object]:
    """Swap a link's token for a session. Links can be used again until they expire.

    Raises Refused (401) for a token that is unknown, expired or a removed member's, and
    sqlite3.Error.
    """
    member = None
    if isinstance(token, str):
        member = unit.store.member_for_login_token(_hash(token), unit.now_iso())
    if not member:
        raise Refused("That login link is not valid or has expired. Please ask for a new one.",
                      401)
    session = secrets.token_urlsafe(limits.SESSION_TOKEN_BYTES)
    unit.store.add_session(_hash(session), member.id, unit.now_iso(),
                           unit.iso_from_now(days=unit.settings.session_days))
    return {"session": session, "member_id": member.id, "organiser": member.organiser}


def member_for(unit: Unit, session: str) -> Member:
    """The member logged in with this session. Raises Refused (401) if there is none."""
    member = None
    if session:
        member = unit.store.member_for_session(_hash(session), unit.now_iso())
    if not member:
        raise Refused("Please log in.", 401)
    return member


def log_out(unit: Unit, member: Member, session: str, everywhere: bool) -> None:
    """End this session, or all of the member's. Raises sqlite3.Error."""
    if everywhere:
        unit.store.delete_all_logins(member.id)
    else:
        unit.store.delete_session(_hash(session))

"""Emailed login links and the sessions they open.

The token and session tables hold only hashes. A login link itself is held in the
mail queue until its email is sent or given up on, and is then erased; with the
default sender it is also in the outbox file, which is the email.

Every function raises sqlite3.Error if the database fails. None of them reads or
writes files.
"""
from __future__ import annotations

import hashlib
import secrets

from . import fields, limits, notices
from .context import Work
from .errors import Refused
from .fields import Body
from .models import MailKind, Member, Recipient

TOKEN_BYTES = 32


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def request_link(work: Work, body: Body) -> None:
    """Queue a login link for a current member. Says nothing about who is a member.

    Unknown, removed and over-limit addresses are silently ignored. Raises
    Refused(400) only if no address is given.
    """
    address = body.get("email")
    if not isinstance(address, str):
        raise Refused(400, "An email address is needed.")
    key = fields.clean_email(address).casefold()[:limits.EMAIL_MAX]
    recent = work.db.count_link_requests(key, work.now - limits.HOUR)
    if recent >= work.config.login_links_per_hour:
        return
    work.db.add_link_request(key, work.now)
    member = work.db.member_by_key(key)
    if member is None or not member.active:
        return
    token = secrets.token_urlsafe(TOKEN_BYTES)
    days = work.config.login_link_days
    expires = work.now + days * limits.DAY
    work.db.add_login_token(_hash(token), member.id, expires)
    notices.send(work, MailKind.LOGIN, Recipient.of(member),
                 {"link": f"{work.config.site_url}/login?token={token}", "days": str(days)},
                 expires_at=expires)


def log_in(work: Work, body: Body) -> dict[str, object]:
    """Exchange {token} from a login link for a session.

    Raises Refused(401) if the token is missing, unknown, expired or belongs to
    a removed member.
    """
    token = body.get("token")
    member = (work.db.member_for_login_token(_hash(token), work.now)
              if isinstance(token, str) else None)
    if member is None:
        raise Refused(401, "That login link is no longer valid. Please ask for a new one.")
    session = secrets.token_urlsafe(TOKEN_BYTES)
    work.db.add_session(_hash(session), member.id,
                        work.now + work.config.session_days * limits.DAY)
    return {"session": session, "member_id": member.id, "organiser": member.organiser}


def member_for(work: Work, session: str) -> Member:
    """Raises Refused(401) unless the session is current and its owner a member."""
    member = work.db.member_for_session(_hash(session), work.now)
    if member is None:
        raise Refused(401, "Please log in.")
    return member


def log_out(work: Work, member: Member, session: str, everywhere: bool) -> None:
    if everywhere:
        end_all(work, member.id)
    else:
        work.db.delete_session(_hash(session))


def end_all(work: Work, member_id: int) -> None:
    work.db.delete_sessions(member_id)
    work.db.delete_login_tokens(member_id)


def tidy(work: Work) -> None:
    """Throw away what has expired: logins, link requests and old mail."""
    work.db.purge_logins(work.now, work.now - limits.DAY)
    work.db.purge_mail(work.now - limits.SENT_MAIL_KEPT_SECONDS)

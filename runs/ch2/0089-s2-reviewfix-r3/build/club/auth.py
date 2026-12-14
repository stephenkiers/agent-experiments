"""Login links and sessions. Only hashes of tokens and session keys are stored."""
import hashlib
import secrets
from datetime import timedelta
from typing import Tuple

from .errors import NotLoggedIn
from .limits import LOGIN_RATE_WINDOW_HOURS, TOKEN_BYTES
from .models import MailKind, Member
from .notify import queue_email
from .parsing import Login, LoginRequest, Logout
from .unit import Unit

ORGANISER_HAS_LOGGED_IN = "organiser_has_logged_in"


def digest(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def request_login_link(unit: Unit, request: LoginRequest) -> None:
    """Queue a link if the address is a member's and is not over the hourly limit.

    Says nothing either way, so nobody can find out who is a member. The token itself
    is made when the mail is sent (see delivery.py).
    """
    since = unit.now - timedelta(hours=LOGIN_RATE_WINDOW_HOURS)
    if unit.repo.count_login_requests(request.email, since) >= unit.settings.login_links_per_hour:
        return
    unit.repo.record_login_request(request.email, unit.now)
    member = unit.repo.member_by_email(request.email)
    if member and member.active:
        queue_email(unit, MailKind.LOGIN, member)


def log_in(unit: Unit, request: Login) -> Tuple[str, Member]:
    """Exchange a link token for a session key. Raises NotLoggedIn."""
    member = unit.repo.member_for_token(digest(request.token), unit.now)
    if member is None:
        raise NotLoggedIn("That link has expired or is not valid. Ask for a new one.")
    session = secrets.token_urlsafe(TOKEN_BYTES)
    expires = unit.now + timedelta(days=unit.settings.session_days)
    unit.repo.add_session(digest(session), member.id, expires)
    if member.organiser:
        unit.repo.set_flag(ORGANISER_HAS_LOGGED_IN)
    return session, member


def member_for_session(unit: Unit, session: str) -> Member:
    """Raises NotLoggedIn."""
    member = unit.repo.member_for_session(digest(session), unit.now)
    if member is None:
        raise NotLoggedIn("Please log in.")
    return member


def log_out(unit: Unit, session: str, request: Logout) -> None:
    """End this session, or every session and login link. unit.actor must be set."""
    assert unit.actor is not None
    if not request.everywhere:
        unit.repo.delete_session(digest(session))
        return
    unit.repo.delete_sessions_of(unit.actor.id)
    unit.repo.delete_tokens_of(unit.actor.id)
    unit.repo.drop_mail_to(unit.actor.id, MailKind.LOGIN)

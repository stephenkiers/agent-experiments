"""Members, login links and sessions.

Every function may raise sqlite3.Error from storage, besides the refusals it names.
"""

import hashlib
import secrets
from dataclasses import dataclass, replace
from datetime import timedelta

from club import bookings, messages
from club.action import Action
from club.errors import Refusal, Refused
from club.models import Member
from club.store import CredentialKind

LINK_LIFETIME = timedelta(days=7)
SESSION_LIFETIME = timedelta(days=90)
MAX_LINKS_PER_HOUR = 20
MAX_LIVE_LINKS = 50
MAX_LIVE_SESSIONS = 10
MAX_ACTIVE_MEMBERS = 1000
FIRST_ORGANISER_NAME = "Organiser"


@dataclass(frozen=True)
class NewMember:
    email: str
    name: str
    phone: str
    organiser: bool


@dataclass(frozen=True)
class Session:
    token: str
    member: Member


def _digest(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def ensure_first_organiser(action: Action, email: str) -> None:
    """On an empty club, create the first organiser; otherwise do nothing."""
    if action.tx.count_members() == 0:
        action.tx.add_member(email, FIRST_ORGANISER_NAME, "", True)


def request_login_link(action: Action, email: str) -> None:
    """Email a login link to an active member.

    Unknown and removed addresses, and more than MAX_LINKS_PER_HOUR requests, send
    nothing and look the same to the caller, so membership is not revealed.
    """
    member = action.tx.member_by_email(email)
    if member is None or not member.active:
        return
    recent = action.tx.count_credentials_since(
        CredentialKind.LOGIN_LINK, member.id, action.now - timedelta(hours=1)
    )
    if recent >= MAX_LINKS_PER_HOUR:
        return
    token = secrets.token_urlsafe(32)
    action.tx.add_credential(
        CredentialKind.LOGIN_LINK,
        _digest(token),
        member.id,
        action.now,
        action.now + LINK_LIFETIME,
        MAX_LIVE_LINKS,
    )
    action.tx.queue_mail(messages.login_link(member, token))


def log_in(action: Action, link_token: str) -> Session:
    """Start a session from a link. Refused(NOT_LOGGED_IN) if the link is not valid."""
    member = action.tx.credential_owner(CredentialKind.LOGIN_LINK, _digest(link_token), action.now)
    if member is None:
        raise Refused(Refusal.NOT_LOGGED_IN, "this login link is not valid; ask for a new one")
    token = secrets.token_urlsafe(32)
    action.tx.add_credential(
        CredentialKind.SESSION,
        _digest(token),
        member.id,
        action.now,
        action.now + SESSION_LIFETIME,
        MAX_LIVE_SESSIONS,
    )
    return Session(token, member)


def authenticate(action: Action, session_token: str) -> Member:
    """The member using a session. Refused(NOT_LOGGED_IN) if it is not valid."""
    member = action.tx.credential_owner(CredentialKind.SESSION, _digest(session_token), action.now)
    if member is None:
        raise Refused(Refusal.NOT_LOGGED_IN, "please log in")
    return member


def add_member(action: Action, new: NewMember) -> int:
    """Add a member, or switch a removed one back on under the same id.

    Refused(CONFLICT) if the address belongs to an active member or the club is full.
    """
    existing = action.tx.member_by_email(new.email)
    if existing is not None and existing.active:
        raise Refused(Refusal.CONFLICT, "a member with this email already exists")
    if action.tx.count_active_members() >= MAX_ACTIVE_MEMBERS:
        raise Refused(Refusal.CONFLICT, "the club has reached its member limit")
    if existing is None:
        return action.tx.add_member(new.email, new.name, new.phone, new.organiser)
    action.tx.save_member(
        replace(
            existing,
            name=new.name,
            phone=new.phone,
            organiser=new.organiser,
            active=True,
        )
    )
    return existing.id


def remove_member(action: Action, member_id: int) -> None:
    """Switch a member off, keeping their history. Repeating it does nothing.

    Refused(NOT_FOUND) for an unknown id, Refused(CONFLICT) for the last organiser.
    """
    member = action.member(member_id)
    if not member.active:
        return
    if member.organiser and action.tx.count_active_organisers() == 1:
        raise Refused(Refusal.CONFLICT, "the club must keep at least one organiser")
    action.tx.save_member(replace(member, active=False))
    action.tx.revoke_credentials(member.id)
    action.tx.remove_as_contact(member.id)
    bookings.release_all(action, member.id)
    action.tx.queue_mail(messages.membership_ended(member))

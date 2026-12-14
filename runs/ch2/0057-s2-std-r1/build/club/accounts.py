"""Logging in, and who belongs to the club.

Every function also fails as ``Context.work`` does.
"""

import hashlib
import secrets
from datetime import timedelta

from club import settling
from club.context import Context
from club.errors import Conflict, Forbidden, NotFound, NotLoggedIn, TooMany
from club.models import Member
from club.store import Records

LINK_LIFETIME = timedelta(days=7)
SESSION_LIFETIME = timedelta(days=90)
LOGIN_REQUESTS_PER_HOUR = 10
ALL_LOGIN_REQUESTS_PER_HOUR = 2000
MAX_MEMBERS = 5000


def _digest(secret: str) -> str:
    """Only digests of login tokens and sessions are stored."""
    return hashlib.sha256(secret.encode()).hexdigest()


def ensure_first_organiser(context: Context) -> None:
    """On a club with no members, make ORGANISER_EMAIL its organiser."""
    email = context.config.organiser_email
    with context.work() as (records, _now):
        if records.member_count() == 0:
            records.add_member(email, email.split("@")[0], "", organiser=True)


def request_login(context: Context, email: str) -> None:
    """Email a login link if the address belongs to a current member.

    An unknown address is accepted in the same way, so that nobody can find out
    who is a member. Raises TooMany after too many requests in an hour.
    """
    with context.work() as (records, now):
        for_email, in_all = records.login_request_counts(email, now - timedelta(hours=1))
        if for_email >= LOGIN_REQUESTS_PER_HOUR or in_all >= ALL_LOGIN_REQUESTS_PER_HOUR:
            raise TooMany("too many login links asked for; try again in an hour")
        records.add_login_request(email, now)
        member = records.member_by_email(email)
        if member is not None and member.active:
            token = secrets.token_urlsafe(32)
            records.delete_expired_logins(now)
            records.add_login_token(_digest(token), member.id, now + LINK_LIFETIME)
            records.queue_email(context.writer.login(member, token))


def log_in(context: Context, token: str) -> tuple[str, Member]:
    """Exchange a login token for a session. Raises NotLoggedIn if it is not valid."""
    with context.work() as (records, now):
        member = records.token_member(_digest(token), now)
        if member is None:
            raise NotLoggedIn("this login link is not valid or has expired")
        session = secrets.token_urlsafe(32)
        records.add_session(_digest(session), member.id, now + SESSION_LIFETIME)
        return session, member


def session_member(context: Context, session: str) -> Member:
    """Raises NotLoggedIn unless the session is current and the member still belongs."""
    with context.work() as (records, now):
        member = records.session_member(_digest(session), now)
        if member is None:
            raise NotLoggedIn("please log in")
        return member


def require_organiser(member: Member) -> None:
    """Raises Forbidden unless the member is an organiser."""
    if not member.organiser:
        raise Forbidden("only an organiser can do that")


def current_member(records: Records, member_id: int) -> Member:
    """Raises NotFound if there is no such member, or they have been removed."""
    member = records.member(member_id)
    if member is None or not member.active:
        raise NotFound("no such member")
    return member


def add_member(context: Context, email: str, name: str, phone: str, organiser: bool) -> int:
    """Add a member, or bring back a removed one with the same email.

    Raises Conflict if the email is already a current member's, or the club is full.
    """
    with context.work() as (records, _now):
        existing = records.member_by_email(email)
        if existing is None:
            if records.member_count() >= MAX_MEMBERS:
                raise Conflict("the member limit has been reached")
            return records.add_member(email, name, phone, organiser)
        if existing.active:
            raise Conflict("that email address already belongs to a member")
        records.reactivate_member(existing.id, name, phone, organiser)
        return existing.id


def remove_member(context: Context, member_id: int) -> None:
    """Switch a member off, keeping their history, and free their future places.

    Removing a removed member does nothing. Raises NotFound for an unknown id,
    and Conflict for the only organiser.
    """
    with context.work() as (records, now):
        member = records.member(member_id)
        if member is None:
            raise NotFound("no such member")
        if not member.active:
            return
        if member.organiser and records.active_organiser_count() == 1:
            raise Conflict("the club must keep at least one organiser")
        records.deactivate_member(member_id)
        for trip in records.upcoming_trips(now):
            booking = records.booking(trip.id, member_id)
            if booking is not None:
                before = settling.snapshot(records, trip)
                records.delete_booking(booking.id)
                settling.settle(context, records, trip, before, now)

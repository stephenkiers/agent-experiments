"""Logging in and looking after the membership.

Every method may also raise sqlite3.Error, ClockError or OSError (reading the clock).
"""

import hashlib
import secrets
from dataclasses import replace
from datetime import datetime, timedelta

from walking import messages
from walking.clock import Clock
from walking.config import Config
from walking.domain import CredentialKind, Member, Reason, Refused
from walking.settle import settle, stored_trip
from walking.store import Store, Tx

_LOGIN_LIFE = timedelta(days=7)
_SESSION_LIFE = timedelta(days=90)
_LOGIN_LINKS_PER_HOUR = 20
_SESSIONS_PER_MEMBER = 20


def _digest(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


class Accounts:
    def __init__(self, store: Store, clock: Clock, config: Config) -> None:
        self._store = store
        self._clock = clock
        self._config = config

    def ensure_first_organiser(self, email: str) -> None:
        """On a new database, create the club's first organiser.

        Precondition: `email` is a checked address.
        """
        with self._store.transaction() as tx:
            if not tx.has_members():
                tx.add_member(email, "Organiser", "", organiser=True)

    def request_login(self, email: str) -> None:
        """Email a login link to an active member.

        Does nothing, without saying so, for other addresses or once a member has
        had the hourly limit, so that callers cannot discover who is a member.
        """
        with self._store.transaction() as tx:
            now = self._clock.now()
            member = tx.member_by_email(email)
            if member is None or not member.active:
                return
            recent = tx.credentials_since(
                member.id, CredentialKind.LOGIN, now - timedelta(hours=1)
            )
            if recent >= _LOGIN_LINKS_PER_HOUR:
                return
            token = secrets.token_urlsafe(32)
            tx.add_credential(
                _digest(token), CredentialKind.LOGIN, member.id, now, now + _LOGIN_LIFE
            )
            tx.queue_mail(messages.login(member, token))

    def log_in(self, token: str) -> tuple[str, Member]:
        """Exchange a login token for a new session.

        Raises Refused (UNAUTHENTICATED) if the token is unknown, expired or its
        member has been removed.
        """
        with self._store.transaction() as tx:
            now = self._clock.now()
            member = tx.credential_owner(_digest(token), CredentialKind.LOGIN, now)
            if member is None:
                raise Refused(Reason.UNAUTHENTICATED, "that login link is not valid; ask again")
            session = secrets.token_urlsafe(32)
            tx.add_credential(
                _digest(session), CredentialKind.SESSION, member.id, now, now + _SESSION_LIFE
            )
            tx.keep_newest_credentials(member.id, CredentialKind.SESSION, _SESSIONS_PER_MEMBER)
        return session, member

    def member_for_session(self, session: str) -> Member:
        """Who is calling. Raises Refused (UNAUTHENTICATED) if the session is not good."""
        with self._store.transaction() as tx:
            member = tx.credential_owner(
                _digest(session), CredentialKind.SESSION, self._clock.now()
            )
        if member is None:
            raise Refused(Reason.UNAUTHENTICATED, "log in first")
        return member

    def add_member(self, email: str, name: str, phone: str, organiser: bool) -> int:
        """Add a member, or bring back a removed one under the same id and history.

        Raises Refused (CONFLICT) if an active member already has this email.
        """
        with self._store.transaction() as tx:
            existing = tx.member_by_email(email)
            if existing is None:
                return tx.add_member(email, name, phone, organiser)
            if existing.active:
                raise Refused(Reason.CONFLICT, "there is already a member with that email")
            tx.save_member(
                replace(existing, name=name, phone=phone, organiser=organiser, active=True)
            )
            return existing.id

    def remove_member(self, member_id: int) -> None:
        """Switch a member off, log them out and free their places on future trips.

        Removing a removed member does nothing. Raises Refused: NOT_FOUND for an
        unknown id, CONFLICT for the only organiser.
        """
        with self._store.transaction() as tx:
            member = tx.member(member_id)
            if member is None:
                raise Refused(Reason.NOT_FOUND, "no such member")
            if not member.active:
                return
            if member.organiser and tx.active_organisers() == 1:
                raise Refused(Reason.CONFLICT, "the club needs at least one organiser")
            tx.save_member(replace(member, active=False))
            tx.delete_credentials(member_id)
            self._free_places(tx, member, self._clock.now())

    def _free_places(self, tx: Tx, member: Member, now: datetime) -> None:
        for trip_id in tx.booked_trip_ids(member.id):
            if stored_trip(tx, trip_id).open(now):
                tx.delete_booking(trip_id, member.id)
                settle(tx, trip_id, now, self._config)

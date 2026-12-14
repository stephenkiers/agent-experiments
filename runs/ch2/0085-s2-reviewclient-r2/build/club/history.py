"""What organisers can look back at: the log and the emails that have not gone."""

from __future__ import annotations

import sqlite3
from datetime import timedelta
from typing import List

from . import clock as timeutil
from .context import Club
from .models import Json, MailStatus, Page
from .store import auth as auth_store
from .store import history as store
from .store import mail as mail_store


def log_page(club: Club, conn: sqlite3.Connection, which: Page) -> List[Json]:
    """The newest entries (further back with an offset), oldest first.

    Call inside a transaction. Raises sqlite3.Error.
    """
    entries = store.page(conn, which)
    ids = [i for entry in entries for i in (entry.by_id, entry.member_id) if i is not None]
    names = store.member_names(conn, ids)
    titles = store.trip_titles(conn, [entry.trip_id for entry in entries if entry.trip_id is not None])
    return [{
        "at": timeutil.iso(entry.at), "at_local": club.when(entry.at), "action": entry.action.value,
        "by": entry.by_id,
        "by_name": "automatic" if entry.by_id is None else names.get(entry.by_id),
        "member_id": entry.member_id,
        "member_name": None if entry.member_id is None else names.get(entry.member_id),
        "trip_id": entry.trip_id,
        "trip_title": None if entry.trip_id is None else titles.get(entry.trip_id),
        "details": entry.details,
    } for entry in entries]


def failures_page(conn: sqlite3.Connection, which: Page) -> List[Json]:
    """Emails that have failed and not gone. Call inside a transaction. Raises sqlite3.Error."""
    # Bodies are left out: a login email would let the reader sign in as someone else.
    return [{
        "id": mail.id, "to": mail.message.to, "subject": mail.message.subject,
        "kind": mail.message.kind.value, "error": mail.error, "attempts": mail.attempts,
        "first_failed_at": mail.first_failed_at, "last_attempt_at": mail.last_attempt_at,
        "given_up": mail.status == MailStatus.FAILED,
    } for mail in mail_store.failures(conn, which)]


def purge(club: Club, conn: sqlite3.Connection) -> None:
    """The retention rule: drop old log entries, finished emails and expired logins.

    Trips, bookings and members are kept. Call inside a transaction. Raises
    ClockError, OSError and sqlite3.Error.
    """
    now, settings = club.now(), club.settings()
    store.delete_older_than(conn, now - timedelta(days=settings.log_retention_days))
    mail_store.delete_older_than(conn, now - timedelta(days=settings.mail_retention_days))
    auth_store.delete_expired(conn, now)

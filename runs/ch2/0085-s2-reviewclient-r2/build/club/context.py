"""What the club's rules need to work with: storage, time, settings and mail."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Optional

from . import clock as timeutil
from .clock import Clock
from .config import Config, Settings
from .errors import Refused
from .mail import Mailer
from .models import Json, LogAction, LogEntry, MailKind, Member, Trip
from .store import history as history_store
from .store import members as member_store
from .store import trips as trip_store
from .store.database import Database


class Club:
    def __init__(self, db: Database, clock: Clock, config: Config, mailer: Mailer) -> None:
        self.db, self.clock, self.config, self.mailer = db, clock, config, mailer

    def now(self) -> datetime:
        """Raises ClockError or OSError."""
        return self.clock.now()

    def settings(self) -> Settings:
        """Current settings. Does not raise."""
        return self.config.load()

    def when(self, moment: datetime) -> str:
        """A time written the way people in the club read it."""
        return timeutil.local_text(moment, self.settings().timezone)

    def record(self, conn: sqlite3.Connection, actor: Optional[Member], action: LogAction,
               trip_id: Optional[int] = None, member_id: Optional[int] = None,
               details: Optional[Json] = None) -> None:
        """Add to the history organisers read at GET /log. `actor` is None for automatic changes.

        Call inside a transaction. Raises ClockError, OSError and sqlite3.Error.
        """
        entry = LogEntry(self.now(), actor.id if actor else None, action, trip_id, member_id,
                         details or {})
        history_store.insert(conn, entry)

    def trip_mail(self, conn: sqlite3.Connection, kind: MailKind, member: Member, trip: Trip,
                  by_organiser: str = "", guest: str = "", reason: str = "",
                  news: str = "") -> None:
        """Queue an email about a trip; replies go to its contacts, else the club contact.

        Call inside a transaction. Raises ClockError, OSError and sqlite3.Error.
        """
        values = {"title": trip.title, "when": self.when(trip.starts_at),
                  "link": self.settings().site_url + "/login", "by_organiser": by_organiser,
                  "guest": guest, "reason": reason, "news": news}
        reply_to = [c.email for c in trip_store.contacts(conn, trip.id)]
        self.mailer.queue(conn, kind, member, values, trip_id=trip.id, reply_to=reply_to)


def get_member(conn: sqlite3.Connection, member_id: int) -> Member:
    """An active member. Raises Refused (404) or sqlite3.Error."""
    member = member_store.by_id(conn, member_id)
    if member is None or not member.active:
        raise Refused(404, "No such member.")
    return member


def get_trip(conn: sqlite3.Connection, trip_id: int) -> Trip:
    """Raises Refused (404) or sqlite3.Error."""
    trip = trip_store.by_id(conn, trip_id)
    if trip is None:
        raise Refused(404, "No such trip.")
    return trip

"""The records the service works with, and its fixed sets of values."""
from __future__ import annotations

import datetime as dt
import enum
from dataclasses import dataclass


class BookingStatus(str, enum.Enum):
    GOING = "going"
    WAITING = "waiting"


class Role(enum.Enum):
    """Who may call a route."""

    ANYONE = "anyone"
    MEMBER = "member"
    ORGANISER = "organiser"


class MailKind(str, enum.Enum):
    """Each has a wording file, templates/<value>.txt."""

    LOGIN = "login"
    GOING = "going"
    WAITING = "waiting"
    ADDED_GOING = "added_going"
    ADDED_WAITING = "added_waiting"
    BOOKING_CHANGED = "booking_changed"
    DROPPED = "dropped"
    DROPPED_BY_ORGANISER = "dropped_by_organiser"
    PROMOTED = "promoted"
    OFFER = "offer"
    REMINDER = "reminder"
    TRIP_CHANGED = "trip_changed"
    CANCELLED = "cancelled"
    LATE_PLACE = "late_place"
    ALERT = "alert"


# Mail that describes one member's booking, so goes stale when it changes.
BOOKING_MAIL = (
    MailKind.GOING, MailKind.WAITING, MailKind.ADDED_GOING, MailKind.ADDED_WAITING,
    MailKind.BOOKING_CHANGED, MailKind.DROPPED, MailKind.DROPPED_BY_ORGANISER,
    MailKind.PROMOTED, MailKind.OFFER, MailKind.REMINDER,
)


class Action(str, enum.Enum):
    """What the log records."""

    ADDED_MEMBER = "added member"
    READDED_MEMBER = "re-added member"
    CHANGED_MEMBER = "changed member"
    REMOVED_MEMBER = "removed member"
    RECOVERED_ORGANISER = "recovered organiser"
    CREATED_TRIP = "created trip"
    CHANGED_TRIP = "changed trip"
    CANCELLED_TRIP = "cancelled trip"
    SIGNED_UP = "signed up"
    CHANGED_BOOKING = "changed booking"
    REPLACED_GUEST = "replaced guest"
    REMOVED_GUEST = "removed guest"
    DROPPED_OUT = "dropped out"
    PROMOTED = "promoted"
    ACCEPTED = "accepted place"
    RESTORED = "restored booking"


@dataclass(frozen=True)
class Member:
    id: int
    email: str
    email_key: str
    name: str
    phone: str
    organiser: bool
    hidden: bool  # left off the list other members see
    active: bool  # removed members are kept, switched off
    verified: bool  # has logged in using a link sent to this address


@dataclass(frozen=True)
class Trip:
    id: int
    title: str
    details: str
    starts_at: dt.datetime
    places: int
    cancelled: bool


@dataclass(frozen=True)
class Booking:
    """A member and any guests: a "party" that goes, or waits, together."""

    id: int  # also the order people joined in
    trip_id: int
    member_id: int
    status: BookingStatus
    guests: tuple[str, ...]

    @property
    def party_size(self) -> int:
        return 1 + len(self.guests)


@dataclass(frozen=True)
class QueuedMail:
    id: int
    uid: str
    kind: MailKind
    member_id: int | None
    recipient: str
    trip_id: int | None
    values: dict[str, str]  # what the wording file's $words are filled with
    created_at: dt.datetime
    retry_since: dt.datetime
    expires_at: dt.datetime | None
    attempts: int
    last_error: str | None
    abandoned: bool


@dataclass(frozen=True)
class LogEntry:
    id: int
    at: dt.datetime
    actor_id: int | None  # None when the service did it
    actor_name: str | None
    action: Action
    trip_id: int | None
    trip_title: str | None
    member_id: int | None
    member_name: str | None
    detail: dict[str, object]


@dataclass(frozen=True)
class Page:
    limit: int
    offset: int = 0

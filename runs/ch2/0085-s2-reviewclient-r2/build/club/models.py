"""The club's records and the fixed sets of values they use.

A member's sign-up for a trip is stored as a Booking. "Booking" names the record;
"sign up" is only the action that makes one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Tuple

# Replies to the screens and decoded request bodies: JSON objects.
Json = Dict[str, object]


class _Text(str, Enum):
    """An enum stored and shown as its value."""

    def __str__(self) -> str:
        return str(self.value)


class Role(_Text):
    """Who may call a route."""

    ANYONE = "anyone"
    MEMBER = "member"
    ORGANISER = "organiser"


class BookingStatus(_Text):
    GOING = "going"
    WAITING = "waiting"
    OUT = "out"


class MailStatus(_Text):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"  # given up
    DROPPED = "dropped"  # no longer true, so never sent


class MailKind(_Text):
    """Each has a file templates/<value>.txt."""

    LOGIN = "login"
    SIGNED_UP = "signed_up"
    WAITING = "waiting"
    PROMOTED = "promoted"
    PLACE_FREE = "place_free"
    DROPPED_OUT = "dropped_out"
    GUEST_ADDED = "guest_added"
    GUEST_REMOVED = "guest_removed"
    REMINDER = "reminder"
    CHANGED = "changed"
    CANCELLED = "cancelled"
    ORGANISER_ALERT = "organiser_alert"


class LogAction(_Text):
    SIGNED_UP = "signed_up"
    GUEST_ADDED = "guest_added"
    GUEST_REMOVED = "guest_removed"
    DROPPED_OUT = "dropped_out"
    ACCEPTED = "accepted"
    MOVED_UP = "moved_up"
    TRIP_CREATED = "trip_created"
    TRIP_CHANGED = "trip_changed"
    TRIP_CANCELLED = "trip_cancelled"
    MEMBER_ADDED = "member_added"
    MEMBER_CHANGED = "member_changed"
    MEMBER_REMOVED = "member_removed"


@dataclass(frozen=True)
class Member:
    id: int
    email: str
    name: str
    phone: str
    organiser: bool
    unlisted: bool
    active: bool


@dataclass(frozen=True)
class MemberDetails:
    """What an organiser supplies to add a member."""

    email: str
    name: str
    phone: str
    organiser: bool
    unlisted: bool


@dataclass(frozen=True)
class Trip:
    id: int
    title: str
    description: str
    starts_at: datetime
    places: int
    cancelled: bool


@dataclass(frozen=True)
class Booking:
    trip_id: int
    member_id: int
    status: BookingStatus
    guests: Tuple[str, ...]
    queue_no: int

    @property
    def party_size(self) -> int:
        """The member plus any guests."""
        return 1 + len(self.guests)


@dataclass(frozen=True)
class Entry:
    """A live booking together with the member who holds it."""

    booking: Booking
    member: Member


@dataclass(frozen=True)
class OutgoingMail:
    """One email as handed to a mail sender."""

    to: str
    subject: str
    body: str
    kind: MailKind
    reply_to: Tuple[str, ...]

    def as_json(self) -> Json:
        """The form a mail sender receives."""
        return {"to": self.to, "subject": self.subject, "body": self.body,
                "kind": self.kind.value, "reply_to": list(self.reply_to)}


@dataclass(frozen=True)
class QueuedMail:
    id: int
    key: str
    member_id: int
    trip_id: Optional[int]
    message: OutgoingMail
    status: MailStatus
    created_at: datetime
    attempts: int
    error: Optional[str]
    first_failed_at: Optional[str]
    last_attempt_at: Optional[str]


@dataclass(frozen=True)
class LogEntry:
    at: datetime
    by_id: Optional[int]
    action: LogAction
    trip_id: Optional[int]
    member_id: Optional[int]
    details: Json


@dataclass(frozen=True)
class Page:
    limit: int
    offset: int


@dataclass(frozen=True)
class BookingRequest:
    """The body of a sign-up, drop-out or accept call."""

    member_id: Optional[int]
    guest_name: str = ""
    over_limit: bool = False
    guest_only: bool = False


@dataclass(frozen=True)
class TripChanges:
    """The fields of a PATCH /trips/{id} that were supplied; None means not supplied."""

    title: Optional[str] = None
    description: Optional[str] = None
    places: Optional[int] = None
    starts_at: Optional[datetime] = None
    contacts: Optional[List[int]] = None

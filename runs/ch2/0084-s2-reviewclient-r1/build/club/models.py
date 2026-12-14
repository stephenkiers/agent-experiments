"""The things the service deals in."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class BookingStatus(str, Enum):
    GOING = "going"
    WAITING = "waiting"


class MailState(str, Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class MailKind(str, Enum):
    """Each kind is worded by templates/<value>.txt."""

    LOGIN = "login"
    REMINDER = "reminder"
    SIGNED_UP = "signed_up"
    WAITING = "waiting"
    PROMOTED = "promoted"
    PLACE_FREE = "place_free"
    DROPPED_OUT = "dropped_out"
    TRIP_CHANGED = "trip_changed"
    CANCELLED = "cancelled"
    ORGANISER_NOTICE = "organiser_notice"

    @classmethod
    def for_status(cls, status: BookingStatus) -> MailKind:
        """The mail that tells someone where their booking stands."""
        return cls.SIGNED_UP if status is BookingStatus.GOING else cls.WAITING


class Action(str, Enum):
    """What the history at GET /log records."""

    SIGNED_UP = "signed_up"
    JOINED_WAITING_LIST = "joined_waiting_list"
    ADDED_GUEST = "added_guest"
    REMOVED_GUEST = "removed_guest"
    GAVE_PLACE = "gave_place"
    PROMOTED = "promoted"
    ACCEPTED_PLACE = "accepted_place"
    DROPPED_OUT = "dropped_out"
    CREATED_TRIP = "created_trip"
    CHANGED_TRIP = "changed_trip"
    CANCELLED_TRIP = "cancelled_trip"
    ADDED_MEMBER = "added_member"
    CHANGED_MEMBER = "changed_member"
    REMOVED_MEMBER = "removed_member"


@dataclass(frozen=True)
class Member:
    id: int
    email: str
    name: str
    phone: str
    organiser: bool
    active: bool


@dataclass(frozen=True)
class Trip:
    id: int
    title: str
    description: str
    starts_at: str          # UTC, as made by times.iso
    places: int
    cancelled: bool


@dataclass(frozen=True)
class Booking:
    """One member and their guests on one trip. They are never split up."""

    trip_id: int
    member: Member
    status: BookingStatus
    guests: tuple[str, ...]
    seq: int                # order of joining the queue, or of getting a place

    @property
    def size(self) -> int:
        """Places taken: the member and their guests."""
        return 1 + len(self.guests)


@dataclass(frozen=True)
class MailMessage:
    """What a mail sender is given."""

    id: str
    to: str
    subject: str
    body: str
    kind: str
    reply_to: list[str]


@dataclass(frozen=True)
class QueuedMail:
    id: str
    recipient: str
    kind: MailKind
    subject: str
    context: dict[str, str]
    reply_to: list[str]
    created_at: str
    expires_at: str | None
    attempts: int
    error: str              # a MailErrorCategory value, or "" if nothing has gone wrong
    state: MailState
    request_id: str


@dataclass(frozen=True)
class LogEntry:
    at: str
    actor_id: int | None
    actor_name: str | None
    action: str
    member_id: int | None
    member_name: str | None
    trip_id: int | None
    trip_title: str | None
    details: dict[str, object]

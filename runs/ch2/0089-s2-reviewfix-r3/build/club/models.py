"""The records the club works with, and the fixed sets of values."""
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Tuple


class Role(Enum):
    ANYONE = "anyone"
    MEMBER = "member"
    ORGANISER = "organiser"


class BookingStatus(str, Enum):
    GOING = "going"
    WAITING = "waiting"


class MailState(str, Enum):
    PENDING = "pending"
    SENT = "sent"
    DROPPED = "dropped"          # no longer true or wanted
    UNDELIVERED = "undelivered"  # never arrived and will not be tried again


class MailKind(str, Enum):
    """Each value is also the name of its file in templates/."""
    LOGIN = "login"
    REMINDER = "reminder"
    PROMOTED = "promoted"
    PLACE_FREE = "place_free"
    PLACE_FREE_WITH_GUEST = "place_free_with_guest"
    LATE_PLACE_ORGANISER = "late_place_organiser"
    BOOKED_BY_ORGANISER = "booked_by_organiser"
    DROPPED_BY_ORGANISER = "dropped_by_organiser"
    GUEST_REMOVED_BY_ORGANISER = "guest_removed_by_organiser"
    CHANGED = "changed"
    CANCELLED = "cancelled"


class LogAction(str, Enum):
    MEMBER_ADDED = "member_added"
    MEMBER_CHANGED = "member_changed"
    MEMBER_REMOVED = "member_removed"
    TRIP_CREATED = "trip_created"
    TRIP_CHANGED = "trip_changed"
    TRIP_CANCELLED = "trip_cancelled"
    SIGNED_UP = "signed_up"
    BOOKING_CHANGED = "booking_changed"
    ACCEPTED = "accepted"
    DROPPED_OUT = "dropped_out"
    GUEST_REMOVED = "guest_removed"
    PROMOTED = "promoted"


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
    starts_at: datetime
    places: int
    cancelled: bool


@dataclass(frozen=True)
class Booking:
    """A member and their guests, who always go or wait together. id is the queue order."""
    id: int
    trip_id: int
    member_id: int
    status: BookingStatus
    guests: Tuple[str, ...]
    accept_from: Optional[datetime]  # set while others have first call on a late place

    @property
    def places(self) -> int:
        return 1 + len(self.guests)


@dataclass(frozen=True)
class Seat:
    """A booking together with the member who made it."""
    booking: Booking
    member: Member


@dataclass(frozen=True)
class Mail:
    """A queued email. The recipient is member_id if set, else the address in to_addr."""
    id: int
    kind: MailKind
    member_id: Optional[int]
    trip_id: Optional[int]
    to_addr: str
    context: Dict[str, str]
    state: MailState
    subject: Optional[str]
    created_at: datetime
    attempts: int
    last_attempt_at: Optional[datetime]
    last_error: Optional[str]


@dataclass(frozen=True)
class Message:
    """An email as handed to a sender."""
    to: str
    subject: str
    body: str
    kind: MailKind
    reply_to: List[str]

    def as_json(self) -> Dict[str, object]:
        return {"to": self.to, "subject": self.subject, "body": self.body,
                "kind": self.kind.value, "reply_to": self.reply_to}


@dataclass(frozen=True)
class LogEntry:
    id: int
    at: datetime
    action: LogAction
    actor_id: Optional[int]
    actor_name: Optional[str]
    member_id: Optional[int]
    member_name: Optional[str]
    trip_id: Optional[int]
    trip_title: Optional[str]
    detail: Dict[str, object]

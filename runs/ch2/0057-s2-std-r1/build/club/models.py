"""The club's records."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class BookingStatus(Enum):
    GOING = "going"
    WAITING = "waiting"


class MailKind(Enum):
    LOGIN = "login"
    REMINDER = "reminder"
    BOOKING = "booking"
    DROPOUT = "dropout"
    PROMOTED = "promoted"
    OFFER = "offer"
    RESCHEDULED = "rescheduled"
    CANCELLED = "cancelled"
    EMPTY_PLACE = "empty_place"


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
    empty_alert_sent: bool


@dataclass(frozen=True)
class Booking:
    """A member's place, or wait, on a trip, together with their guest if they bring one."""

    id: int
    trip_id: int
    member: Member
    guest_name: str | None
    status: BookingStatus

    @property
    def size(self) -> int:
        return 1 if self.guest_name is None else 2


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    body: str
    kind: MailKind

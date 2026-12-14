"""The club's terms: members, trips, bookings and the reasons a request is refused."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum, StrEnum


class BookingStatus(StrEnum):
    GOING = "going"
    WAITING = "waiting"


class CredentialKind(StrEnum):
    LOGIN = "login"
    SESSION = "session"


class MailKind(StrEnum):
    LOGIN = "login"
    REMINDER = "reminder"
    BOOKING = "booking"
    OFFER = "offer"
    TRIP_CHANGE = "trip_change"
    CANCELLATION = "cancellation"
    EMPTY_PLACE = "empty_place"


class Reason(Enum):
    INVALID = "invalid"
    UNAUTHENTICATED = "unauthenticated"
    FORBIDDEN = "forbidden"
    NOT_FOUND = "not_found"
    CONFLICT = "conflict"


class Refused(Exception):
    """A request the club's rules do not allow. The message is safe to show the caller."""

    def __init__(self, reason: Reason, message: str) -> None:
        super().__init__(message)
        self.reason = reason
        self.message = message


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
    alerted: bool
    """Whether the contacts have been told about an empty place."""

    def started(self, now: datetime) -> bool:
        return now >= self.starts_at

    def open(self, now: datetime) -> bool:
        """Whether bookings on this trip can still change."""
        return not self.cancelled and not self.started(now)


@dataclass(frozen=True)
class Booking:
    """One member, and perhaps their guest, on one trip."""

    trip_id: int
    member_id: int
    guest_name: str | None
    status: BookingStatus
    queue_no: int
    offered: bool
    """Whether this waiting booking has been emailed about a place it can accept."""
    reminded: bool

    @property
    def places(self) -> int:
        return 1 if self.guest_name is None else 2

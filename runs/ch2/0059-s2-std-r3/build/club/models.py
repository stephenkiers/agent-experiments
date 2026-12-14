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
    OFFER = "offer"
    TRIP_CHANGE = "trip_change"
    EMPTY_PLACE = "empty_place"
    MEMBERSHIP = "membership"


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
    empty_place_alerted: bool


@dataclass(frozen=True)
class Booking:
    """A member's claim on a trip, with their guest if they bring one.

    Ids only ever increase, so they give the order of the waiting list.
    """

    id: int
    trip_id: int
    member_id: int
    status: BookingStatus
    guest_name: str | None

    @property
    def size(self) -> int:
        return 1 if self.guest_name is None else 2


@dataclass(frozen=True)
class Mail:
    to: str
    subject: str
    body: str
    kind: MailKind

"""The records the service works with, and its fixed sets of words."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional

# A JSON object in a reply.
Json = Dict[str, object]


class Status(str, Enum):
    """Whether a booking has a place."""

    GOING = "going"
    WAITING = "waiting"


class Audience(str, Enum):
    """Who may call an address."""

    ANYONE = "anyone"  # no login needed
    MEMBER = "member"
    ORGANISER = "organiser"


class MailKind(str, Enum):
    """Each has a file of the same name in templates/."""

    LOGIN = "login"
    REMINDER = "reminder"
    PROMOTED = "promoted"
    PLACE_FREE = "place_free"
    PLACE_FREE_ORGANISERS = "place_free_organisers"
    EMPTY_PLACE = "empty_place"
    SIGNED_UP_FOR_YOU = "signed_up_for_you"
    WAITING_FOR_YOU = "waiting_for_you"
    DROPPED_OUT_FOR_YOU = "dropped_out_for_you"
    GUEST_REMOVED_FOR_YOU = "guest_removed_for_you"
    TRIP_CHANGED = "trip_changed"
    TRIP_CANCELLED = "trip_cancelled"


class MailState(str, Enum):
    """Where a queued mail has got to."""

    QUEUED = "queued"
    SENDING = "sending"  # claimed by the mailer; must not be deleted under it
    GAVE_UP = "gave_up"


class Action(str, Enum):
    """What the history records."""

    SIGNED_UP = "signed up"
    JOINED_WAITING = "joined waiting list"
    SET_GUEST = "set guest"
    GIVEN_PLACE = "given a place"
    REMOVED_GUEST = "removed guest"
    DROPPED_OUT = "dropped out"
    LEFT_WAITING = "left waiting list"
    ACCEPTED = "accepted a place"
    PROMOTED = "promoted"
    ADDED_MEMBER = "added member"
    CHANGED_MEMBER = "changed member"
    REMOVED_MEMBER = "removed member"
    TAKEN_OFF = "taken off trip"
    CREATED_TRIP = "created trip"
    CHANGED_TRIP = "changed trip"
    CANCELLED_TRIP = "cancelled trip"


@dataclass(frozen=True)
class Member:
    """Someone in the club; `active` is False once removed."""

    id: int
    email: str
    name: str
    phone: str
    organiser: bool
    active: bool


@dataclass(frozen=True)
class Trip:
    """`starts_at` is epoch seconds."""

    id: int
    title: str
    description: str
    starts_at: int
    places: int
    cancelled: bool


def places_needed(guest_name: Optional[str]) -> int:
    """A member takes one place, and a guest another."""
    return 2 if guest_name else 1


@dataclass(frozen=True)
class Booking:
    """One member's place, or wait, on one trip."""

    id: int  # also the order of the waiting list
    trip_id: int
    member_id: int
    status: Status
    guest_name: Optional[str]

    @property
    def places(self) -> int:
        """1, or 2 with a guest."""
        return places_needed(self.guest_name)


@dataclass(frozen=True)
class Attendee:
    """A booking with its member."""

    booking: Booking
    member: Member


@dataclass(frozen=True)
class Recipient:
    """Someone to write to. `member_id` is None for the club's shared address."""

    email: str
    name: str
    member_id: Optional[int]

    @staticmethod
    def of(member: Member) -> Recipient:
        """The member as someone to write to."""
        return Recipient(member.email, member.name, member.id)


@dataclass(frozen=True)
class HistoryEntry:
    """One line of the history, with names filled in."""

    id: int
    at: int
    actor_id: Optional[int]
    actor_name: Optional[str]
    action: str
    trip_id: Optional[int]
    trip_title: Optional[str]
    member_id: Optional[int]
    member_name: Optional[str]
    details: str


@dataclass(frozen=True)
class QueuedMail:
    """An undelivered mail."""

    id: int
    key: str
    recipient: str
    subject: str
    body: str
    kind: MailKind
    reply_to: Optional[str]  # JSON list
    template_values: Optional[str]  # JSON; set if the template couldn't be read yet
    member_id: Optional[int]
    trip_id: Optional[int]
    expires_at: int
    attempts: int
    error: Optional[str]
    state: MailState
    withdrawn: bool

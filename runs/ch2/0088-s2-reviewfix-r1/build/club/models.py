"""The things the service deals with, and the fixed sets of words it uses."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class Status(str, Enum):
    GOING = "going"
    WAITING = "waiting"


class Access(str, Enum):
    ANYONE = "anyone"
    MEMBER = "member"
    ORGANISER = "organiser"


class MailKind(str, Enum):
    """Each has a file of the same name in templates/."""

    LOGIN = "login"
    REMINDER = "reminder"
    PROMOTED = "promoted"
    PLACE_FREE = "place_free"
    PLACE_FREE_FOR_ONE = "place_free_for_one"  # to a party too big for what is free
    ADDED_GOING = "added_going"
    ADDED_WAITING = "added_waiting"
    DROPPED_OUT = "dropped_out"
    GUEST_REMOVED = "guest_removed"
    GUEST_RENAMED = "guest_renamed"
    TRIP_CHANGED = "trip_changed"
    CANCELLED = "cancelled"
    REOPENED = "reopened"
    ORGANISER_ALERT = "organiser_alert"
    CONFIG_PROBLEM = "config_problem"


class Action(str, Enum):
    """What the log records."""

    TRIP_CREATE = "trip.create"
    TRIP_UPDATE = "trip.update"
    TRIP_CANCEL = "trip.cancel"
    TRIP_REOPEN = "trip.reopen"
    SIGNUP = "signup"
    DROPOUT = "dropout"
    ACCEPT = "accept"
    PROMOTE = "promote"
    GUEST_ADD = "guest.add"
    GUEST_REMOVE = "guest.remove"
    GUEST_RENAME = "guest.rename"
    MEMBER_ADD = "member.add"
    MEMBER_REMOVE = "member.remove"
    MEMBER_UPDATE = "member.update"
    MEMBER_RECOVER = "member.recover"  # reinstated by ORGANISER_EMAIL at start-up
    MAIL_RESEND = "mail.resend"


@dataclass(frozen=True)
class Member:
    id: int
    email: str
    email_key: str
    name: str
    phone: str
    organiser: bool
    active: bool


@dataclass(frozen=True)
class Trip:
    id: int
    title: str
    starts_at: int  # seconds since 1970, UTC
    places: int
    cancelled: bool
    schedule: int  # goes up each time the start time changes


@dataclass(frozen=True)
class Booking:
    """One member and any guests; they get places or wait together."""

    id: int  # also the place in the queue
    trip_id: int
    member_id: int
    status: Status
    guests: tuple[str, ...]

    @property
    def size(self) -> int:
        return 1 + len(self.guests)


@dataclass(frozen=True)
class Recipient:
    email: str
    name: str
    member_id: int | None = None

    @classmethod
    def of(cls, member: Member) -> Recipient:
        return cls(member.email, member.name, member.id)


@dataclass(frozen=True)
class Mail:
    """An email in the queue. The wording is filled in when it is sent."""

    id: int
    key: str
    kind: MailKind
    recipient: str
    values: dict[str, str]
    subject: str | None  # known once it has been tried
    trip_id: int | None
    member_id: int | None
    request_id: str
    created_at: int
    expires_at: int
    attempts: int
    sent: bool
    abandoned: bool
    last_error: str | None


@dataclass(frozen=True)
class LogEntry:
    id: int
    at: int
    actor_id: int | None
    actor_name: str | None
    action: Action
    trip_id: int | None
    trip_title: str | None
    member_id: int | None
    member_name: str | None
    detail: dict[str, Any]

"""Checking everything that comes from outside: request bodies and queries.

Each request has a dataclass with a `parse` method. Fields we do not
recognise are refused, so a misspelt one is never silently ignored.
"""
from __future__ import annotations

import datetime as dt
from collections.abc import Mapping
from dataclasses import dataclass

from . import clock
from .errors import InvalidInput
from .limits import (
    MAX_CONTACTS,
    MAX_DETAILS_LENGTH,
    MAX_EMAIL_LENGTH,
    MAX_ID,
    MAX_NAME_LENGTH,
    MAX_PHONE_LENGTH,
    MAX_PLACES,
    MAX_REASON_LENGTH,
    MAX_SECRET_LENGTH,
    MAX_TITLE_LENGTH,
)
from .models import Page


def email_key(address: str) -> str:
    """Addresses are the same if they differ only in case and spaces."""
    return "".join(address.split()).casefold()


def check_email(address: str, what: str = "email") -> str:
    """The address without spaces. Raises InvalidInput if it is not one."""
    value = "".join(address.split())
    local, at, domain = value.partition("@")
    if (len(value) > MAX_EMAIL_LENGTH or not at or not local or not domain or "@" in domain
            or any(c in ',;<>"' or not c.isprintable() for c in value)):
        raise InvalidInput(f"{what} must be one email address")
    return value


class Fields:
    """Reads the fields of one JSON object. Call `finish` when done.

    Every method raises InvalidInput if the value is unsuitable.
    """

    def __init__(self, data: Mapping[str, object]) -> None:
        self._data = data
        self._known: set[str] = set()

    def has(self, key: str) -> bool:
        self._known.add(key)
        return key in self._data

    def _get(self, key: str, default: object = None) -> object:
        self._known.add(key)
        return self._data.get(key, default)

    def text(self, key: str, limit: int, required: bool = True) -> str:
        value = self._get(key, "")
        if not isinstance(value, str) or len(value) > limit:
            raise InvalidInput(f"{key} must be text of at most {limit} characters")
        value = value.strip()
        if required and not value:
            raise InvalidInput(f"{key} is required")
        return value

    def line(self, key: str, limit: int, required: bool = True) -> str:
        """Text on one line: names and titles end up in email subjects."""
        return " ".join(self.text(key, limit, required).split())

    def flag(self, key: str) -> bool:
        value = self._get(key, False)
        if not isinstance(value, bool):
            raise InvalidInput(f"{key} must be true or false")
        return value

    def number(self, key: str, low: int, high: int) -> int:
        value = self._get(key)
        if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
            raise InvalidInput(f"{key} must be a whole number from {low} to {high}")
        return value

    def member_id(self) -> int | None:
        return None if self._get("member_id") is None else self.number("member_id", 1, MAX_ID)

    def email(self, key: str = "email") -> str:
        return check_email(self.text(key, MAX_EMAIL_LENGTH), key)

    def time(self, key: str) -> dt.datetime:
        value = self._get(key)
        if isinstance(value, str):
            try:
                return clock.parse(value)
            except (ValueError, OverflowError):
                pass
        raise InvalidInput(f"{key} must be a time like 2027-05-01T08:00:00Z")

    def ids(self, key: str, limit: int) -> tuple[int, ...]:
        value = self._get(key)
        if not isinstance(value, list) or len(value) > limit:
            raise InvalidInput(f"{key} must be a list of at most {limit} member ids")
        found: set[int] = set()
        for item in value:
            if not isinstance(item, int) or isinstance(item, bool) or not 0 < item <= MAX_ID:
                raise InvalidInput(f"{key} must be a list of member ids")
            found.add(item)
        return tuple(sorted(found))

    def finish(self) -> None:
        """Refuse anything that was not asked about."""
        unknown = sorted(set(self._data) - self._known)
        if unknown:
            raise InvalidInput(f"not recognised: {', '.join(unknown)[:MAX_TITLE_LENGTH]}")


Body = Mapping[str, object]


def no_fields(data: Body) -> None:
    Fields(data).finish()


@dataclass(frozen=True)
class LinkRequest:
    email: str

    @classmethod
    def parse(cls, data: Body) -> LinkRequest:
        fields = Fields(data)
        result = cls(fields.email())
        fields.finish()
        return result


@dataclass(frozen=True)
class LogIn:
    token: str

    @classmethod
    def parse(cls, data: Body) -> LogIn:
        fields = Fields(data)
        result = cls(fields.text("token", MAX_SECRET_LENGTH))
        fields.finish()
        return result


@dataclass(frozen=True)
class LogOut:
    everywhere: bool

    @classmethod
    def parse(cls, data: Body) -> LogOut:
        fields = Fields(data)
        result = cls(fields.flag("everywhere"))
        fields.finish()
        return result


@dataclass(frozen=True)
class NewMember:
    email: str
    name: str
    phone: str
    organiser: bool

    @classmethod
    def parse(cls, data: Body) -> NewMember:
        fields = Fields(data)
        result = cls(
            fields.email(),
            fields.line("name", MAX_NAME_LENGTH),
            fields.line("phone", MAX_PHONE_LENGTH, required=False),
            fields.flag("organiser"),
        )
        fields.finish()
        return result


@dataclass(frozen=True)
class MemberChanges:
    """None means "leave as it is"."""

    email: str | None
    name: str | None
    phone: str | None
    organiser: bool | None
    hidden: bool | None

    @classmethod
    def parse(cls, data: Body) -> MemberChanges:
        fields = Fields(data)
        result = cls(
            fields.email() if fields.has("email") else None,
            fields.line("name", MAX_NAME_LENGTH) if fields.has("name") else None,
            fields.line("phone", MAX_PHONE_LENGTH, False) if fields.has("phone") else None,
            fields.flag("organiser") if fields.has("organiser") else None,
            fields.flag("hidden") if fields.has("hidden") else None,
        )
        fields.finish()
        return result


@dataclass(frozen=True)
class NewTrip:
    title: str
    starts_at: dt.datetime
    places: int
    details: str
    contacts: tuple[int, ...] | None

    @classmethod
    def parse(cls, data: Body) -> NewTrip:
        fields = Fields(data)
        result = cls(
            fields.line("title", MAX_TITLE_LENGTH),
            fields.time("starts_at"),
            fields.number("places", 1, MAX_PLACES),
            fields.text("details", MAX_DETAILS_LENGTH, required=False),
            fields.ids("contacts", MAX_CONTACTS) if fields.has("contacts") else None,
        )
        fields.finish()
        return result


@dataclass(frozen=True)
class TripChanges:
    """None means "leave as it is"."""

    title: str | None
    starts_at: dt.datetime | None
    places: int | None
    details: str | None
    contacts: tuple[int, ...] | None

    @classmethod
    def parse(cls, data: Body) -> TripChanges:
        fields = Fields(data)
        result = cls(
            fields.line("title", MAX_TITLE_LENGTH) if fields.has("title") else None,
            fields.time("starts_at") if fields.has("starts_at") else None,
            fields.number("places", 1, MAX_PLACES) if fields.has("places") else None,
            fields.text("details", MAX_DETAILS_LENGTH, False) if fields.has("details") else None,
            fields.ids("contacts", MAX_CONTACTS) if fields.has("contacts") else None,
        )
        fields.finish()
        return result


@dataclass(frozen=True)
class Cancellation:
    reason: str

    @classmethod
    def parse(cls, data: Body) -> Cancellation:
        fields = Fields(data)
        result = cls(fields.text("reason", MAX_REASON_LENGTH, required=False))
        fields.finish()
        return result


@dataclass(frozen=True)
class SignUp:
    member_id: int | None
    guest_name: str | None
    replace_guest: bool  # guest_name takes over from a guest already booked
    old_guest_name: str | None  # which one, if there are several
    over_limit: bool
    restore: bool  # put back a booking lost when the member was removed

    @classmethod
    def parse(cls, data: Body) -> SignUp:
        fields = Fields(data)

        def optional_name(key: str) -> str | None:
            if not fields.has(key) or data[key] is None:
                return None
            return fields.line(key, MAX_NAME_LENGTH)

        result = cls(
            fields.member_id(),
            optional_name("guest_name"),
            fields.flag("replace_guest"),
            optional_name("old_guest_name"),
            fields.flag("over_limit"),
            fields.flag("restore"),
        )
        fields.finish()
        if result.replace_guest and result.guest_name is None:
            raise InvalidInput("guest_name is required to replace a guest")
        if result.old_guest_name is not None and not result.replace_guest:
            raise InvalidInput("old_guest_name is only used with replace_guest")
        if result.restore and (result.guest_name is not None or result.member_id is None):
            raise InvalidInput("restore takes a member_id and no guest_name")
        return result


@dataclass(frozen=True)
class DropOut:
    member_id: int | None
    guest_only: bool

    @classmethod
    def parse(cls, data: Body) -> DropOut:
        fields = Fields(data)
        result = cls(fields.member_id(), fields.flag("guest_only"))
        fields.finish()
        return result


@dataclass(frozen=True)
class Accept:
    member_id: int | None

    @classmethod
    def parse(cls, data: Body) -> Accept:
        fields = Fields(data)
        result = cls(fields.member_id())
        fields.finish()
        return result


def query_number(query: Mapping[str, str], key: str, default: int, low: int, high: int) -> int:
    value = query.get(key)
    if value is None:
        return default
    # The length test keeps int() away from absurdly long input.
    if not (value.isascii() and value.isdigit() and len(value) <= len(str(MAX_ID))
            and low <= int(value) <= high):
        raise InvalidInput(f"{key} must be a whole number from {low} to {high}")
    return int(value)


def check_query(query: Mapping[str, str], *known: str) -> None:
    unknown = sorted(set(query) - set(known))
    if unknown:
        raise InvalidInput(f"not recognised: {', '.join(unknown)[:MAX_TITLE_LENGTH]}")


def page(query: Mapping[str, str], sizes: tuple[int, int], *also: str) -> Page:
    """`limit` and `offset` from a query; `also` names other allowed keys."""
    check_query(query, "limit", "offset", *also)
    default, largest = sizes
    return Page(query_number(query, "limit", default, 1, largest),
                query_number(query, "offset", 0, 0, MAX_ID))

"""The body of each request, parsed and checked. Every `parse` raises Refused (400)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import tzinfo
from typing import FrozenSet, List, Mapping, Optional

from . import limits, validate

Body = Mapping[str, object]

_CONTACTS_MESSAGE = "contacts must be a list of organiser ids."


def _phone(value: object) -> str:
    return validate.text(value, "phone", required=False, limit=limits.MAX_PHONE)


def _description(value: object) -> str:
    return validate.text(value, "description", required=False, limit=limits.MAX_DESCRIPTION, multiline=True)


def _member_id(value: object) -> Optional[int]:
    """None means "myself". Anything unusable becomes 0, which matches nobody."""
    if value is None:
        return None
    return value if type(value) is int else 0


@dataclass(frozen=True)
class LinkRequest:
    email: str

    @staticmethod
    def parse(body: Body) -> LinkRequest:
        return LinkRequest(validate.email(body.get("email")))


@dataclass(frozen=True)
class LoginRequest:
    token: Optional[str]

    @staticmethod
    def parse(body: Body) -> LoginRequest:
        token = body.get("token")
        return LoginRequest(token if isinstance(token, str) else None)


@dataclass(frozen=True)
class LogoutRequest:
    everywhere: bool

    @staticmethod
    def parse(body: Body) -> LogoutRequest:
        return LogoutRequest(validate.flag(body.get("everywhere"), "everywhere"))


@dataclass(frozen=True)
class NewMember:
    email: str
    name: str
    phone: str
    organiser: bool

    @staticmethod
    def parse(body: Body) -> NewMember:
        return NewMember(
            validate.email(body.get("email")),
            validate.text(body.get("name"), "name"),
            _phone(body.get("phone")),
            validate.flag(body.get("organiser"), "organiser"),
        )


@dataclass(frozen=True)
class MemberChanges:
    """None means "leave as it is". `fields` is everything the caller sent."""

    fields: FrozenSet[str]
    name: Optional[str]
    phone: Optional[str]
    organiser: Optional[bool]
    email: Optional[str]

    @staticmethod
    def parse(body: Body) -> MemberChanges:
        return MemberChanges(
            frozenset(body),
            validate.text(body["name"], "name") if "name" in body else None,
            _phone(body["phone"]) if "phone" in body else None,
            validate.flag(body["organiser"], "organiser") if "organiser" in body else None,
            validate.email(body["email"]) if "email" in body else None,
        )


@dataclass(frozen=True)
class NewTrip:
    title: str
    description: str
    starts_at: int
    places: int
    contacts: Optional[List[int]]

    @staticmethod
    def parse(body: Body, zone: tzinfo) -> NewTrip:
        return NewTrip(
            validate.text(body.get("title"), "title"),
            _description(body.get("description")),
            validate.moment(body.get("starts_at"), "starts_at", zone),
            validate.whole_number(body.get("places"), "places"),
            validate.id_list(body["contacts"], "contacts", _CONTACTS_MESSAGE) if "contacts" in body else None,
        )


@dataclass(frozen=True)
class TripChanges:
    """None means "leave as it is"."""

    title: Optional[str]
    description: Optional[str]
    starts_at: Optional[int]
    places: Optional[int]
    contacts: Optional[List[int]]

    @staticmethod
    def parse(body: Body, zone: tzinfo) -> TripChanges:
        return TripChanges(
            validate.text(body["title"], "title") if "title" in body else None,
            _description(body["description"]) if "description" in body else None,
            validate.moment(body["starts_at"], "starts_at", zone) if "starts_at" in body else None,
            validate.whole_number(body["places"], "places") if "places" in body else None,
            validate.id_list(body["contacts"], "contacts", _CONTACTS_MESSAGE) if "contacts" in body else None,
        )


@dataclass(frozen=True)
class CancelRequest:
    reason: str

    @staticmethod
    def parse(body: Body) -> CancelRequest:
        return CancelRequest(validate.text(body.get("reason"), "reason", required=False,
                                           limit=limits.MAX_REASON, multiline=True))


@dataclass(frozen=True)
class SignupRequest:
    member_id: Optional[int]
    guest_name: Optional[str]
    over_limit: bool

    @staticmethod
    def parse(body: Body) -> SignupRequest:
        guest = body.get("guest_name")
        return SignupRequest(
            _member_id(body.get("member_id")),
            None if guest is None else validate.text(guest, "guest_name", limit=limits.MAX_GUEST_NAME),
            validate.flag(body.get("over_limit"), "over_limit"),
        )


@dataclass(frozen=True)
class DropoutRequest:
    member_id: Optional[int]
    guest_only: bool

    @staticmethod
    def parse(body: Body) -> DropoutRequest:
        return DropoutRequest(_member_id(body.get("member_id")),
                              validate.flag(body.get("guest_only"), "guest_only"))


@dataclass(frozen=True)
class AcceptRequest:
    member_id: Optional[int]

    @staticmethod
    def parse(body: Body) -> AcceptRequest:
        return AcceptRequest(_member_id(body.get("member_id")))

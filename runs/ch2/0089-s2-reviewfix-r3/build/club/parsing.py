"""Checks on everything that comes from outside. Each parser raises Invalid if malformed."""
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Mapping, Optional, Tuple

from .clock import parse_iso
from .errors import Invalid
from .limits import (MAX_CONTACTS, MAX_EMAIL_LENGTH, MAX_GUEST_NAME_LENGTH, MAX_ID,
                     MAX_NAME_LENGTH, MAX_PHONE_LENGTH, MAX_PLACES, MAX_REASON_LENGTH,
                     MAX_TITLE_LENGTH, MAX_TOKEN_LENGTH, MIN_PLACES, MIN_TOKEN_LENGTH)

Body = Mapping[str, object]
TOKEN_PATTERN = re.compile(rf"[A-Za-z0-9_-]{{{MIN_TOKEN_LENGTH},{MAX_TOKEN_LENGTH}}}")
TRUE_WORDS, FALSE_WORDS = ("1", "true", "yes"), ("0", "false", "no", "")


def parse_email(value: object) -> str:
    """One address, with any spaces removed."""
    address = "".join(value.split()) if isinstance(value, str) else ""
    local, _, domain = address.partition("@")
    if (not local or not domain or "@" in domain or len(address) > MAX_EMAIL_LENGTH
            or not address.isprintable() or any(c in address for c in ",;<>")):
        raise Invalid("That is not an email address.")
    return address


def parse_text(value: object, name: str, limit: int, required: bool = True) -> str:
    """A single line of text with tidy spacing."""
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise Invalid(f"'{name}' must be text of up to {limit} characters.")
    text = " ".join(value.split())
    if text and not text.isprintable():
        raise Invalid(f"'{name}' contains characters that cannot be used.")
    return text


def parse_flag(body: Body, name: str) -> bool:
    value = body.get(name, False)
    if not isinstance(value, bool):
        raise Invalid(f"'{name}' must be true or false.")
    return value


def parse_id(value: object, name: str) -> int:
    if type(value) is not int or not 0 < value <= MAX_ID:
        raise Invalid(f"'{name}' must be a positive number.")
    return value


def parse_places(value: object) -> int:
    if type(value) is not int or not MIN_PLACES <= value <= MAX_PLACES:
        raise Invalid(f"'places' must be a whole number from {MIN_PLACES} to {MAX_PLACES}.")
    return value


def parse_start_time(value: object) -> datetime:
    try:
        if isinstance(value, str):
            return parse_iso(value)
    except (ValueError, OverflowError):
        pass
    raise Invalid("'starts_at' must be a time like 2027-05-01T08:00:00Z.")


def parse_guest_name(body: Body) -> Optional[str]:
    """None when no guest is mentioned (absent, null or empty)."""
    value = body.get("guest_name")
    if value is None or value == "":
        return None
    return parse_text(value, "guest_name", MAX_GUEST_NAME_LENGTH)


def parse_query_id(query: Mapping[str, str], name: str) -> Optional[int]:
    if name not in query:
        return None
    text = query[name]
    if not re.fullmatch(r"[0-9]{1,15}", text):
        raise Invalid(f"'{name}' must be a positive number.")
    return parse_id(int(text), name)


@dataclass(frozen=True)
class LoginRequest:
    email: str


def parse_login_request(body: Body) -> LoginRequest:
    return LoginRequest(parse_email(body.get("email")))


@dataclass(frozen=True)
class Login:
    token: str


def parse_login(body: Body) -> Login:
    token = body.get("token")
    if not isinstance(token, str) or not TOKEN_PATTERN.fullmatch(token):
        raise Invalid("That is not a login link token.")
    return Login(token)


@dataclass(frozen=True)
class Logout:
    everywhere: bool


def parse_logout(body: Body) -> Logout:
    return Logout(parse_flag(body, "everywhere"))


@dataclass(frozen=True)
class NewMember:
    email: str
    name: str
    phone: str
    organiser: bool


def parse_new_member(body: Body) -> NewMember:
    return NewMember(
        parse_email(body.get("email")),
        parse_text(body.get("name"), "name", MAX_NAME_LENGTH),
        parse_text(body.get("phone", ""), "phone", MAX_PHONE_LENGTH, required=False),
        parse_flag(body, "organiser"))


@dataclass(frozen=True)
class MemberChanges:
    """None means leave as it is."""
    email: Optional[str]
    name: Optional[str]
    phone: Optional[str]
    organiser: Optional[bool]


def parse_member_changes(body: Body) -> MemberChanges:
    return MemberChanges(
        parse_email(body["email"]) if "email" in body else None,
        parse_text(body["name"], "name", MAX_NAME_LENGTH) if "name" in body else None,
        parse_text(body["phone"], "phone", MAX_PHONE_LENGTH, required=False)
        if "phone" in body else None,
        parse_flag(body, "organiser") if "organiser" in body else None)


@dataclass(frozen=True)
class NewTrip:
    title: str
    starts_at: datetime
    places: int


def parse_new_trip(body: Body) -> NewTrip:
    return NewTrip(parse_text(body.get("title"), "title", MAX_TITLE_LENGTH),
                   parse_start_time(body.get("starts_at")), parse_places(body.get("places")))


def parse_contacts(value: object) -> Tuple[int, ...]:
    if not isinstance(value, list) or len(value) > MAX_CONTACTS:
        raise Invalid(f"'contacts' must be a list of up to {MAX_CONTACTS} organiser ids.")
    return tuple(sorted({parse_id(item, "contacts") for item in value}))


@dataclass(frozen=True)
class TripChanges:
    """None means leave as it is."""
    title: Optional[str]
    starts_at: Optional[datetime]
    places: Optional[int]
    contacts: Optional[Tuple[int, ...]]


def parse_trip_changes(body: Body) -> TripChanges:
    return TripChanges(
        parse_text(body["title"], "title", MAX_TITLE_LENGTH) if "title" in body else None,
        parse_start_time(body["starts_at"]) if "starts_at" in body else None,
        parse_places(body["places"]) if "places" in body else None,
        parse_contacts(body["contacts"]) if "contacts" in body else None)


@dataclass(frozen=True)
class Cancellation:
    reason: str


def parse_cancellation(body: Body) -> Cancellation:
    value = body.get("reason")
    if value is None:
        return Cancellation("")
    return Cancellation(parse_text(value, "reason", MAX_REASON_LENGTH, required=False))


@dataclass(frozen=True)
class BookingRequest:
    """For sign-up, accept and drop-out. member_id is None when acting for yourself."""
    member_id: Optional[int]
    guest_name: Optional[str]
    over_limit: bool
    guest_only: bool


def parse_booking_request(body: Body) -> BookingRequest:
    member_id = body.get("member_id")
    return BookingRequest(
        None if member_id is None else parse_id(member_id, "member_id"),
        parse_guest_name(body), parse_flag(body, "over_limit"), parse_flag(body, "guest_only"))


def parse_include_past(query: Mapping[str, str]) -> bool:
    word = query.get("past", "").lower()
    if word not in TRUE_WORDS + FALSE_WORDS:
        raise Invalid("'past' must be true or false.")
    return word in TRUE_WORDS


@dataclass(frozen=True)
class LogQuery:
    trip_id: Optional[int]
    member_id: Optional[int]
    before: Optional[int]


def parse_log_query(query: Mapping[str, str]) -> LogQuery:
    return LogQuery(parse_query_id(query, "trip_id"), parse_query_id(query, "member_id"),
                    parse_query_id(query, "before"))

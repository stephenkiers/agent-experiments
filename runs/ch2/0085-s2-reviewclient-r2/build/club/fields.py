"""Turning request bodies into typed values. Every function raises Refused on bad input."""

from __future__ import annotations

from datetime import datetime
from typing import List, Mapping, Optional

from . import clock
from .errors import Refused
from .models import BookingRequest, Json, MemberDetails, Page, TripChanges

MAX_TITLE_LENGTH = 200
MAX_DESCRIPTION_LENGTH = 5000
MAX_NAME_LENGTH = 100
MAX_PHONE_LENGTH = 50
MAX_GUEST_NAME_LENGTH = 100
MAX_REASON_LENGTH = 1000
MAX_EMAIL_LENGTH = 320
MAX_PLACES = 10_000
MAX_CONTACTS = 20
MIN_YEAR = 2000
MAX_YEAR = 9000
MAX_ID = 2**62
# Longest list any one reply holds; ask for more with ?offset=.
MAX_PAGE_SIZE = 1000
# Formatting characters that are legitimate inside names.
ALLOWED_INVISIBLE = " ‌‍"


def text(body: Json, key: str, limit: int, required: bool = True, multiline: bool = False) -> str:
    """A trimmed string without control characters. Raises Refused (400)."""
    value = body.get(key, "")
    if not isinstance(value, str):
        raise Refused(400, f"'{key}' must be text.")
    value = value.strip()
    if required and not value:
        raise Refused(400, f"'{key}' is needed.")
    if len(value) > limit:
        raise Refused(400, f"'{key}' is too long.")
    allowed = ALLOWED_INVISIBLE + ("\r\n\t" if multiline else "")
    if any(not c.isprintable() and c not in allowed for c in value):
        raise Refused(400, f"'{key}' contains characters that are not allowed.")
    return value


def flag(body: Json, key: str) -> bool:
    """A boolean, False if absent. Raises Refused (400)."""
    value = body.get(key, False)
    if not isinstance(value, bool):
        raise Refused(400, f"'{key}' must be true or false.")
    return value


def normalise_email(value: str) -> str:
    """The address with all spaces removed. Raises ValueError if it is not one."""
    value = "".join(value.split())
    local, _, domain = value.partition("@")
    if (not local or not domain or "@" in domain or len(value) > MAX_EMAIL_LENGTH
            or not value.isprintable() or any(c in value for c in ",;<>")):
        raise ValueError("not an email address")
    return value


def email(body: Json, key: str = "email") -> str:
    """The address with all spaces removed. Compare with `.lower()`."""
    try:
        return normalise_email(text(body, key, MAX_EMAIL_LENGTH))
    except ValueError:
        raise Refused(400, "That is not an email address.") from None


def title(body: Json) -> str:
    """Raises Refused (400)."""
    return text(body, "title", MAX_TITLE_LENGTH)


def description(body: Json) -> str:
    """Optional. Raises Refused (400)."""
    return text(body, "description", MAX_DESCRIPTION_LENGTH, required=False, multiline=True)


def name(body: Json) -> str:
    """Raises Refused (400)."""
    return text(body, "name", MAX_NAME_LENGTH)


def phone(body: Json) -> str:
    """Optional. Raises Refused (400)."""
    return text(body, "phone", MAX_PHONE_LENGTH, required=False)


def reason(body: Json) -> str:
    """Optional. Raises Refused (400)."""
    return text(body, "reason", MAX_REASON_LENGTH, required=False, multiline=True)


def places(body: Json) -> int:
    """Raises Refused (400)."""
    value = body.get("places")
    if type(value) is not int or not 1 <= value <= MAX_PLACES:
        raise Refused(400, "'places' must be a whole number, 1 or more.")
    return value


def starts_at(body: Json) -> datetime:
    """A time with a zone. Whether it is in the future is a trip rule, not checked here."""
    value = body.get("starts_at")
    try:
        if not isinstance(value, str):
            raise ValueError("not text")
        moment = clock.parse(value)
    except (ValueError, OverflowError):
        raise Refused(400, "'starts_at' must be a time such as 2027-05-01T08:00:00Z.") from None
    if not MIN_YEAR <= moment.year <= MAX_YEAR:
        raise Refused(400, "'starts_at' is out of range.")
    return moment


def contacts(body: Json) -> List[int]:
    """Member ids; whether they are organisers is checked by the caller. Raises Refused (400)."""
    value = body.get("contacts")
    if not isinstance(value, list) or not all(type(i) is int for i in value):
        raise Refused(400, "'contacts' must be a list of organiser ids.")
    if len(value) > MAX_CONTACTS:
        raise Refused(400, f"A trip can have at most {MAX_CONTACTS} contacts.")
    return list(value)


def trip_changes(body: Json) -> TripChanges:
    """Check every supplied field. Raises Refused (400)."""
    return TripChanges(
        title=title(body) if "title" in body else None,
        description=description(body) if "description" in body else None,
        places=places(body) if "places" in body else None,
        starts_at=starts_at(body) if "starts_at" in body else None,
        contacts=contacts(body) if "contacts" in body else None,
    )


def member_details(body: Json) -> MemberDetails:
    """Raises Refused (400)."""
    return MemberDetails(email(body), name(body), phone(body),
                         flag(body, "organiser"), flag(body, "unlisted"))


def signup_request(body: Json) -> BookingRequest:
    """Raises Refused (400)."""
    return BookingRequest(
        _member_id(body),
        guest_name=text(body, "guest_name", MAX_GUEST_NAME_LENGTH, required=False),
        over_limit=flag(body, "over_limit"),
    )


def dropout_request(body: Json) -> BookingRequest:
    """Raises Refused (400)."""
    return BookingRequest(_member_id(body), guest_only=flag(body, "guest_only"))


def accept_request(body: Json) -> BookingRequest:
    """Never refuses."""
    return BookingRequest(_member_id(body))


def _member_id(body: Json) -> Optional[int]:
    value = body.get("member_id")
    if value is None:
        return None
    # No member has id 0, so the permission and existence checks refuse anything odd.
    return value if type(value) is int else 0


def page(query: Mapping[str, List[str]]) -> Page:
    """?limit= (at most MAX_PAGE_SIZE, the default) and ?offset=."""

    def number(key: str, default: int) -> int:
        values = query.get(key)
        if not values:
            return default
        raw = values[0]
        if not raw.isdecimal() or int(raw) >= MAX_ID:
            raise Refused(400, f"'{key}' must be a whole number.")
        return int(raw)

    return Page(min(number("limit", MAX_PAGE_SIZE), MAX_PAGE_SIZE), number("offset", 0))

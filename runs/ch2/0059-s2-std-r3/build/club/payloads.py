"""Turns request bodies into typed requests. Every function raises Refused(INVALID)."""

import json
from collections.abc import Mapping

from club import validation
from club.accounts import NewMember
from club.bookings import GuestChoice, GuestRequest
from club.trips import NewTrip, TripChange

MAX_TOKEN = 200


def json_object(raw: bytes) -> dict[str, object]:
    """The body as a JSON object; an empty body counts as ``{}``."""
    if not raw.strip():
        return {}
    try:
        data: object = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError) as error:
        raise validation.invalid("the body is not valid JSON") from error
    if not isinstance(data, dict):
        raise validation.invalid("the body must be a JSON object")
    return {str(key): value for key, value in data.items()}


def only(body: Mapping[str, object], *fields: str) -> None:
    """Refuse fields that are not expected, so that a typo is not silently ignored."""
    if not set(body) <= set(fields):
        allowed = ", ".join(fields) or "none"
        raise validation.invalid(f"unexpected field; allowed fields: {allowed}")


def login_request(body: Mapping[str, object]) -> str:
    only(body, "email")
    return validation.email(body.get("email"))


def login(body: Mapping[str, object]) -> str:
    only(body, "token")
    return validation.text(body.get("token"), "token", MAX_TOKEN)


def new_member(body: Mapping[str, object]) -> NewMember:
    only(body, "email", "name", "phone", "organiser")
    return NewMember(
        email=validation.email(body.get("email")),
        name=validation.text(body.get("name"), "name", validation.MAX_NAME),
        phone=validation.phone(body.get("phone")),
        organiser=validation.boolean(body.get("organiser", False), "organiser"),
    )


def new_trip(body: Mapping[str, object]) -> NewTrip:
    only(body, "title", "starts_at", "places")
    return NewTrip(
        title=validation.text(body.get("title"), "title", validation.MAX_TITLE),
        starts_at=validation.utc_time(body.get("starts_at"), "starts_at"),
        places=validation.integer(body.get("places"), "places", 1, validation.MAX_PLACES),
    )


def trip_change(body: Mapping[str, object]) -> TripChange:
    only(body, "title", "starts_at", "places", "contacts")
    if not body:
        raise validation.invalid("there is nothing to change")
    return TripChange(
        title=(
            validation.text(body["title"], "title", validation.MAX_TITLE)
            if "title" in body
            else None
        ),
        starts_at=(
            validation.utc_time(body["starts_at"], "starts_at") if "starts_at" in body else None
        ),
        places=(
            validation.integer(body["places"], "places", 1, validation.MAX_PLACES)
            if "places" in body
            else None
        ),
        contacts=_contacts(body["contacts"]) if "contacts" in body else None,
    )


def _contacts(value: object) -> tuple[int, ...]:
    if not isinstance(value, list) or len(value) > validation.MAX_CONTACTS:
        raise validation.invalid(
            f"contacts must be a list of at most {validation.MAX_CONTACTS} member ids"
        )
    ids = (validation.integer(v, "contacts", 1, validation.MAX_ID) for v in value)
    return tuple(dict.fromkeys(ids))


def member_id(body: Mapping[str, object]) -> int | None:
    """The member an organiser is acting for, if one is named."""
    if "member_id" not in body:
        return None
    return validation.integer(body["member_id"], "member_id", 1, validation.MAX_ID)


def guest(body: Mapping[str, object]) -> GuestRequest:
    """No ``guest_name`` leaves the guest alone; null removes the guest."""
    if "guest_name" not in body:
        return GuestRequest(GuestChoice.UNCHANGED)
    if body["guest_name"] is None:
        return GuestRequest(GuestChoice.NONE)
    name = validation.text(body["guest_name"], "guest_name", validation.MAX_NAME)
    return GuestRequest(GuestChoice.NAMED, name)

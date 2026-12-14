"""Checking what arrives in request bodies."""

from .errors import Refused
from .settings import parse_time


def text(body, name, limit=200, required=True):
    """A single line of text, trimmed. Optional fields default to ''."""
    value = body.get(name, None if required else "")
    if not isinstance(value, str):
        raise Refused(400, f"'{name}' must be text.")
    value = " ".join(value.split())
    if required and not value:
        raise Refused(400, f"'{name}' is required.")
    if len(value) > limit:
        raise Refused(400, f"'{name}' is too long.")
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise Refused(400, f"'{name}' contains invalid characters.") from None
    return value


def flag(body, name):
    value = body.get(name, False)
    if not isinstance(value, bool):
        raise Refused(400, f"'{name}' must be true or false.")
    return value


def whole_number(body, name):
    value = body.get(name)
    if type(value) is not int or not 1 <= value <= 10_000:
        raise Refused(400, f"'{name}' must be a whole number from 1 to 10000.")
    return value


def moment(body, name, zone):
    try:
        return parse_time(text(body, name), zone)
    except (ValueError, OverflowError, OSError):
        raise Refused(400, f"'{name}' must be a time such as 2027-05-01T08:00:00Z.") from None


def guest(body):
    """None means "no guest"; a name means that guest."""
    if body["guest_name"] is None:
        return None
    return text(body, "guest_name", limit=100, required=False) or None


def trip(body, zone, partial=False):
    readers = {
        "title": lambda: text(body, "title"),
        "starts_at": lambda: moment(body, "starts_at", zone),
        "places": lambda: whole_number(body, "places"),
    }
    return {name: read() for name, read in readers.items() if not partial or name in body}

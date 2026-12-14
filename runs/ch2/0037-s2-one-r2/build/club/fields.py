"""Checks on values that arrive in requests."""
from . import clock
from .errors import Refused


def text(body, name, required=True, limit=200):
    value = body.get(name)
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused(400, f"'{name}' must be text")
    value = " ".join(value.split())  # also removes line breaks, which end up in subjects
    if required and not value:
        raise Refused(400, f"'{name}' is required")
    if len(value) > limit:
        raise Refused(400, f"'{name}' is too long")
    return value


def email(body, name="email"):
    value = text(body, name, limit=254).lower()
    local, at, domain = value.partition("@")
    if not (local and at and domain) or " " in value or "@" in domain:
        raise Refused(400, f"'{name}' is not an email address")
    return value


def flag(body, name):
    value = body.get(name, False)
    if not isinstance(value, bool):
        raise Refused(400, f"'{name}' must be true or false")
    return value


def whole_number(value, name):
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 1_000_000:
        raise Refused(400, f"'{name}' must be a whole number, at least 1")
    return value


def future_time(body, name, now):
    try:
        moment = clock.parse(text(body, name))
    except (ValueError, OverflowError):
        raise Refused(400, f"'{name}' must be a time like 2027-05-01T08:00:00Z")
    if moment <= now:
        raise Refused(400, f"'{name}' must be in the future")
    return clock.to_text(moment)

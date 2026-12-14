"""Checking the values that arrive in request bodies."""

from .clock import parse_time
from .errors import Refused


def text(body, key, *, required=True, limit=200, multiline=False):
    value = body.get(key)
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused(400, f"{key} must be text")
    value = value.strip()
    if required and not value:
        raise Refused(400, f"{key} must not be empty")
    if len(value) > limit:
        raise Refused(400, f"{key} is too long")
    allowed = "\n\r\t" if multiline else ""
    if any(not c.isprintable() and c not in allowed for c in value):
        raise Refused(400, f"{key} contains characters that are not allowed")
    return value


def email(body, key="email"):
    value = text(body, key, limit=254).lower()
    local, _, domain = value.partition("@")
    if not local or not domain or any(c in value for c in ' ,;<>"'):
        raise Refused(400, f"{key} is not an email address")
    return value


def flag(body, key, default=False):
    value = body.get(key, default)
    if not isinstance(value, bool):
        raise Refused(400, f"{key} must be true or false")
    return value


def places(body):
    value = body.get("places")
    if type(value) is not int or not 1 <= value <= 10000:
        raise Refused(400, "places must be a whole number, 1 or more")
    return value


def future_time(body, key, now):
    try:
        moment = parse_time(text(body, key))
    except (ValueError, OverflowError):
        raise Refused(400, f"{key} must be a time like 2027-05-01T08:00:00Z") from None
    # The upper limit keeps date arithmetic safely in range.
    if not now < moment or moment.year > 9000:
        raise Refused(400, f"{key} must be in the future")
    return moment

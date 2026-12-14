"""Checks on what callers send."""
from . import clock
from .errors import Refused


def text(body, key, required=True, limit=200, lines=False):
    value = body.get(key)
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise Refused(400, f"{key} must be text")
    value = value.strip() if lines else " ".join(value.split())
    if required and not value:
        raise Refused(400, f"{key} is required")
    if len(value) > limit:
        raise Refused(400, f"{key} is too long")
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise Refused(400, f"{key} is not valid text")
    return value


def flag(body, key):
    value = body.get(key, False)
    if not isinstance(value, bool):
        raise Refused(400, f"{key} must be true or false")
    return value


def whole_number(value, key, low=1, high=10_000):
    if type(value) is not int or not low <= value <= high:
        raise Refused(400, f"{key} must be a whole number from {low} to {high}")
    return value


def start_time(value, now):
    if isinstance(value, str):
        try:
            moment = clock.parse(value)
            if 2000 <= moment.year <= 2200:
                if moment <= now:
                    raise Refused(400, "starts_at must be in the future")
                return moment
        except (ValueError, OverflowError):
            pass
    raise Refused(400, "starts_at must be a time like 2027-05-01T08:00:00Z")


def email_key(address):
    """Addresses are the same if they differ only in case and spaces."""
    return "".join(address.split()).lower()


def email(body):
    address = "".join(text(body, "email", limit=254).split())
    local, at, domain = address.partition("@")
    if not (local and at and domain) or "@" in domain or any(c in address for c in ",;<>\""):
        raise Refused(400, "email is not a valid address")
    return address

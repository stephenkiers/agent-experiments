"""Checks on values sent in request bodies. Each one raises ApiError(400) with a plain message."""

from .errors import ApiError
from .timeutil import parse_utc


def text(value, label, limit, required=False):
    """Return the text, stripped. `label` names the field in messages, e.g. 'title'."""
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ApiError(400, f"The {label} must be text.")
    value = value.strip()
    if required and not value:
        raise ApiError(400, f"Please give the {label}.")
    if len(value) > limit:
        raise ApiError(400, f"The {label} is too long; please keep it to {limit} characters.")
    return value


def flag(value, label, default):
    """Return a true/false value, or `default` if none was sent."""
    if value is None:
        return default
    if not isinstance(value, bool):
        raise ApiError(400, f"'{label}' must be true or false.")
    return value


def places(value):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ApiError(400, "The number of places must be a whole number.")
    if value < 1:
        raise ApiError(400, "A trip needs at least one place.")
    return value


def when(value):
    """Parse a time sent by a client. Returns it in UTC."""
    try:
        return parse_utc(value)
    except ValueError:
        raise ApiError(
            400,
            "The start time must be an ISO 8601 time in UTC, such as 2027-05-01T08:00:00Z.",
        ) from None

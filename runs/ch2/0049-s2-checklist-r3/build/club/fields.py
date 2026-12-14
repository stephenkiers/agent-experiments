"""Checking what arrives in request bodies."""
from .errors import invalid


def text(body, key, max_length=200, allow_empty=False):
    value = body.get(key)
    if not isinstance(value, str):
        raise invalid(f"'{key}' must be text")
    value = value.strip()
    if not value and not allow_empty:
        raise invalid(f"'{key}' must not be empty")
    if len(value) > max_length:
        raise invalid(f"'{key}' is too long")
    # These values end up in email subjects and bodies.
    if not value.isprintable():
        raise invalid(f"'{key}' must be a single line of ordinary text")
    return value


def whole_number(value, key, minimum=1, maximum=10_000):
    if not isinstance(value, int) or isinstance(value, bool) or not minimum <= value <= maximum:
        raise invalid(f"'{key}' must be a whole number from {minimum} to {maximum}")
    return value


def boolean(body, key, default=False):
    value = body.get(key, default)
    if not isinstance(value, bool):
        raise invalid(f"'{key}' must be true or false")
    return value

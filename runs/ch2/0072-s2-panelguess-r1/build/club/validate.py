"""Checks on what callers send."""
from .errors import Refused


def text(value, what, limit=200, required=True, multiline=False):
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused(f"{what} must be text")
    value = value.strip()
    allowed = "\r\n\t" if multiline else ""
    if any(not c.isprintable() and c not in allowed and not c.isspace() for c in value) or (
            not multiline and len(value.splitlines()) > 1):
        raise Refused(f"{what} contains characters that are not allowed")
    if required and not value:
        raise Refused(f"{what} is needed")
    if len(value) > limit:
        raise Refused(f"{what} is too long (at most {limit} characters)")
    return value


def whole_number(value, what, low=1, high=1_000_000):
    if type(value) is not int or not low <= value <= high:
        raise Refused(f"{what} must be a whole number from {low} to {high}")
    return value


def flag(value, what):
    if type(value) is not bool:
        raise Refused(f"{what} must be true or false")
    return value


def only(body, *allowed):
    unknown = sorted(set(body) - set(allowed))
    if unknown:
        raise Refused(f"Unknown field: {', '.join(unknown)}")

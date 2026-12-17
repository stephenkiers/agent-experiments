"""Small helpers for checking request bodies and email addresses.

Each ``field_*`` helper reads one field from a JSON body (a dict) and either
returns a clean value or raises ``invalid_input`` with a sentence that names
the field, so callers do not repeat the same checks.
"""

import re

from . import clock
from .errors import invalid_input

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_MISSING = object()


def normalise_email(address):
    """Addresses are compared ignoring case and spaces (client answer Q8)."""
    return "".join(str(address).split()).lower()


def looks_like_email(address):
    return isinstance(address, str) and bool(_EMAIL_RE.match(normalise_email(address)))


def _get(body, name, required):
    value = body.get(name, _MISSING)
    if value is _MISSING or value is None:
        if required:
            raise invalid_input(f"'{name}' is required.")
        return _MISSING
    return value


def field_str(body, name, required=True, allow_blank=False, max_length=200, default=None):
    value = _get(body, name, required)
    if value is _MISSING:
        return default
    if not isinstance(value, str):
        raise invalid_input(f"'{name}' must be text.")
    value = value.strip()
    if not value and not allow_blank:
        raise invalid_input(f"'{name}' must not be blank.")
    if len(value) > max_length:
        raise invalid_input(f"'{name}' must be at most {max_length} characters.")
    return value


def field_email(body, name="email", required=True, default=None):
    value = _get(body, name, required)
    if value is _MISSING:
        return default
    if not looks_like_email(value):
        raise invalid_input(f"'{name}' must be an email address.")
    return normalise_email(value)


def field_int(body, name, required=True, minimum=None, maximum=None, default=None):
    value = _get(body, name, required)
    if value is _MISSING:
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        raise invalid_input(f"'{name}' must be a whole number.")
    if minimum is not None and value < minimum:
        raise invalid_input(f"'{name}' must be at least {minimum}.")
    if maximum is not None and value > maximum:
        raise invalid_input(f"'{name}' must be at most {maximum}.")
    return value


def field_bool(body, name, required=True, default=None):
    value = _get(body, name, required)
    if value is _MISSING:
        return default
    if not isinstance(value, bool):
        raise invalid_input(f"'{name}' must be true or false.")
    return value


def field_time(body, name, required=True, default=None):
    """An ISO 8601 time with a zone, returned as an aware UTC datetime."""
    value = _get(body, name, required)
    if value is _MISSING:
        return default
    try:
        return clock.parse_utc(value)
    except ValueError:
        raise invalid_input(
            f"'{name}' must be a time like 2027-05-01T08:00:00Z."
        ) from None


def query_bool(query, name, default=False):
    """Read a true/false flag from the query string, e.g. ?past=true."""
    if name not in query:
        return default
    value = query[name].strip().lower()
    if value in ("true", "1", "yes"):
        return True
    if value in ("false", "0", "no", ""):
        return False
    raise invalid_input(f"'{name}' must be true or false.")

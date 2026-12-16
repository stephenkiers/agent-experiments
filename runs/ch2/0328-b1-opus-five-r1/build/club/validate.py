"""Checks for values arriving in request bodies and query strings.

Each helper either returns the cleaned value or raises ``ApiError`` with code
``invalid_input`` and a sentence naming the field, so handlers stay short:

    title = validate.text(body, "title")
    places = validate.whole_number(body, "places", minimum=1)
"""

import re

from .clock import parse_utc
from .errors import INVALID_INPUT, ApiError

_MISSING = object()
_EMAIL_SHAPE = re.compile(r"^[^@\s]+@[^@\s]+$")


def normalise_email(address):
    """Addresses are compared ignoring case and spaces."""
    return "".join(address.split()).lower()


def is_email(address):
    return isinstance(address, str) and bool(_EMAIL_SHAPE.match(normalise_email(address)))


def _refuse(message):
    raise ApiError(INVALID_INPUT, message)


def _get(body, field, required):
    value = body.get(field, _MISSING)
    if value is _MISSING or value is None:
        if required:
            _refuse(f"'{field}' is required.")
        return _MISSING
    return value


def only(body, allowed):
    """Refuse fields other than ``allowed``, so a misspelt field is not silently ignored."""
    unknown = sorted(set(body) - set(allowed))
    if unknown:
        names = ", ".join(f"'{name}'" for name in unknown)
        _refuse(f"Unexpected field {names}; allowed: {', '.join(sorted(allowed))}.")


def query_id(query, name):
    """An optional whole-number id from the query string, or None."""
    raw = query.get(name)
    if raw is None or raw == "":
        return None
    if not raw.strip().isdigit():
        _refuse(f"'{name}' must be a whole number.")
    return int(raw)


def text(body, field, required=True, max_length=200, allow_blank=False, default=None):
    """A string, trimmed. Blank strings are refused unless ``allow_blank``."""
    value = _get(body, field, required)
    if value is _MISSING:
        return default
    if not isinstance(value, str):
        _refuse(f"'{field}' must be text.")
    value = value.strip()
    if not value and not allow_blank:
        _refuse(f"'{field}' must not be blank.")
    if len(value) > max_length:
        _refuse(f"'{field}' must be at most {max_length} characters.")
    return value


def email(body, field="email", required=True, default=None):
    """An email address, normalised (lower case, no spaces)."""
    value = _get(body, field, required)
    if value is _MISSING:
        return default
    if not is_email(value) or len(value) > 254:
        _refuse(f"'{field}' must be an email address.")
    return normalise_email(value)


def whole_number(body, field, required=True, minimum=None, maximum=None, default=None):
    value = _get(body, field, required)
    if value is _MISSING:
        return default
    if type(value) is not int:  # bool is an int subclass; refuse it too
        _refuse(f"'{field}' must be a whole number.")
    if minimum is not None and value < minimum:
        _refuse(f"'{field}' must be at least {minimum}.")
    if maximum is not None and value > maximum:
        _refuse(f"'{field}' must be at most {maximum}.")
    return value


def boolean(body, field, required=True, default=None):
    value = _get(body, field, required)
    if value is _MISSING:
        return default
    if not isinstance(value, bool):
        _refuse(f"'{field}' must be true or false.")
    return value


def utc_time(body, field, required=True, default=None):
    """An ISO 8601 time with a zone, e.g. 2027-05-01T08:00:00Z; returned as aware UTC."""
    value = _get(body, field, required)
    if value is _MISSING:
        return default
    if not isinstance(value, str):
        _refuse(f"'{field}' must be a time like 2027-05-01T08:00:00Z.")
    try:
        return parse_utc(value)
    except ValueError:
        _refuse(f"'{field}' must be a time like 2027-05-01T08:00:00Z.")


def id_list(body, field, required=True, default=None):
    """A list of whole-number ids, duplicates removed, order kept."""
    value = _get(body, field, required)
    if value is _MISSING:
        return default
    if not isinstance(value, list) or any(type(item) is not int for item in value):
        _refuse(f"'{field}' must be a list of ids.")
    return list(dict.fromkeys(value))


def query_flag(query, name, default=False):
    """A true/false query-string flag such as ``?past=true``."""
    raw = query.get(name)
    if raw is None:
        return default
    lowered = raw.strip().lower()
    if lowered in ("true", "1", "yes"):
        return True
    if lowered in ("false", "0", "no", ""):
        return False
    _refuse(f"'{name}' must be true or false.")

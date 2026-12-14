"""Checking what arrives in request bodies."""
from . import clock
from .errors import Refused


def text(body, key, default=None, max_length=200, required=False, multiline=False):
    value = body.get(key, default)
    if not isinstance(value, str):
        raise Refused(400, f"'{key}' must be text.")
    value = value.strip()
    if not multiline:
        value = " ".join(value.split())
    if required and not value:
        raise Refused(400, f"'{key}' is required.")
    if len(value) > max_length:
        raise Refused(400, f"'{key}' is too long.")
    if any(ord(c) < 32 and c not in "\r\n\t" for c in value):
        raise Refused(400, f"'{key}' has characters that are not allowed.")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused(400, f"'{key}' has characters that are not allowed.") from None
    return value


def flag(body, key, default=False):
    value = body.get(key, default)
    if not isinstance(value, bool):
        raise Refused(400, f"'{key}' must be true or false.")
    return value


def whole_number(body, key, low=1, high=100000):
    value = body.get(key)
    if type(value) is not int or not low <= value <= high:
        raise Refused(400, f"'{key}' must be a whole number from {low} to {high}.")
    return value


def moment(body, key):
    try:
        return clock.parse(body.get(key))
    except ValueError:
        raise Refused(400, f"'{key}' must be a time such as 2027-05-01T08:00:00Z.") from None


def email_key(address):
    """Addresses are compared ignoring case and spaces."""
    return "".join(address.split()).lower()


def email(body, key="email"):
    address = "".join(text(body, key, required=True, max_length=254).split())
    local, at, domain = address.partition("@")
    if not (local and at and domain) or "@" in domain or any(c in address for c in ",;<>\""):
        raise Refused(400, f"'{key}' must be an email address.")
    return address

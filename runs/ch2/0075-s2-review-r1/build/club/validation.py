"""Checks on values that arrive in request bodies."""

import re

from . import clock
from .errors import Refused

# Deliberately narrow: the address goes into an email's "to" field, so nothing
# that could name a second recipient is allowed.
EMAIL = re.compile(r"[^@\s,;:<>()\[\]\"\\]+@[^@\s,;:<>()\[\]\"\\]+")
MAX_PLACES = 10_000


def text(body, field, max_length=200, required=True, multiline=False):
    value = body.get(field, "")
    if not isinstance(value, str):
        raise Refused(400, f"{field} must be a string")
    value = value.replace("\r\n", "\n").strip()
    if required and not value:
        raise Refused(400, f"{field} is required")
    # Line breaks must not reach an email subject, so only long text has them.
    checked = value.replace("\n", "").replace("\t", "") if multiline else value
    if not checked.isprintable():
        raise Refused(400, f"{field} contains characters that are not allowed")
    if len(value) > max_length:
        raise Refused(400, f"{field} is too long")
    return value


def email(body, field="email"):
    value = text(body, field, max_length=254)
    if not EMAIL.fullmatch(value):
        raise Refused(400, f"{field} is not an email address")
    return value


def phone(body):
    return text(body, "phone", max_length=50, required=False)


def boolean(body, field, default):
    value = body.get(field, default)
    if not isinstance(value, bool):
        raise Refused(400, f"{field} must be true or false")
    return value


def places(body):
    value = body.get("places")
    # type() rather than isinstance(): true is not a number of places.
    if type(value) is not int or not 1 <= value <= MAX_PLACES:
        raise Refused(400, f"places must be a whole number from 1 to {MAX_PLACES}")
    return value


def future_time(body, field, now):
    try:
        moment = clock.parse(body.get(field))
    except ValueError:
        raise Refused(400, f"{field} must be a time such as 2027-05-01T08:00:00Z") from None
    if moment <= now:
        raise Refused(400, f"{field} must be in the future")
    return clock.stamp(moment)

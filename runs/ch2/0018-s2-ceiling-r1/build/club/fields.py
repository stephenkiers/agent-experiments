"""Checking what arrives in a request body."""

from . import clock
from .errors import Refusal

MAX_PLACES = 10000


def text(body, key, label, required=True, limit=200):
    value = body.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise Refusal(400, f"Please give {label}.")
        return ""
    value = value.strip() if isinstance(value, str) else value
    if not isinstance(value, str) or len(value) > limit or not value.isprintable():
        raise Refusal(400, f"Please give {label} as one short line of text.")
    return value


def email(body, key="email"):
    value = text(body, key, "an email address", limit=254)
    local, at, domain = value.partition("@")
    if not (local and at and domain) or "@" in domain or len(value.split()) != 1:
        raise Refusal(400, "That does not look like an email address.")
    return value


def flag(body, key, label):
    value = body.get(key, False)
    if type(value) is not bool:
        raise Refusal(400, f"Please say yes or no for {label}.")
    return value


def places(body):
    value = body.get("places")
    if type(value) is not int or not 1 <= value <= MAX_PLACES:
        raise Refusal(400, "Please give the number of places as a whole number above zero.")
    return value


def when(body, key, zone):
    """A start time. Without an offset it means the club's own time."""
    try:
        moment = clock.parse(body[key], assume=zone)
    except (KeyError, TypeError, AttributeError, ValueError, OverflowError):
        moment = None
    if moment is None or not 2000 <= moment.year <= 2200:
        raise Refusal(400, "Please give the start as a full date and time.")
    return clock.stamp(moment)


def member_id(value):
    if type(value) is not int:
        raise Refusal(400, "Please choose a member from the list.")
    return value

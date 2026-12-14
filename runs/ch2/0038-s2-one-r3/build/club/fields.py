"""Checks on values that arrive in request bodies."""

import re

from . import clock
from .errors import Refused


def text(body, name, required=True):
    value = body.get(name)
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused(400, f"'{name}' must be text.")
    value = " ".join(value.split())
    if required and not value:
        raise Refused(400, f"'{name}' is needed.")
    if len(value) > 200:
        raise Refused(400, f"'{name}' is too long.")
    return value


def email(body):
    value = text(body, "email").lower()
    if not re.fullmatch(r"[^@\s,;<>]+@[^@\s,;<>]+", value):
        raise Refused(400, "That does not look like an email address.")
    return value


def time(body, name):
    try:
        return clock.parse(text(body, name))
    except ValueError:
        raise Refused(400, f"'{name}' must be a time such as 2027-05-01T08:00:00Z.")


def places(body):
    value = body.get("places")
    if type(value) is not int or not 1 <= value <= 10000:
        raise Refused(400, "'places' must be a whole number, 1 or more.")
    return value


def flag(body, name):
    value = body.get(name, False)
    if type(value) is not bool:
        raise Refused(400, f"'{name}' must be true or false.")
    return value

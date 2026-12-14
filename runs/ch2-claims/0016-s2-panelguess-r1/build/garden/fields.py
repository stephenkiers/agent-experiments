"""Checking and formatting the values that people send in.

Money is held as a whole number of pence everywhere inside the service.
"""

import re
from datetime import date

from .errors import Refused

_MONEY = re.compile(r"\s*(?:£\s*)?([0-9]{1,9})(?:\.([0-9]{1,2}))?\s*")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_EMAIL = re.compile(r'[^@\s,;<>"\x00-\x1f\x7f]+@[^@\s,;<>"\x00-\x1f\x7f]+')


def money(value, name, allow_zero=False):
    """'£12.5' -> 1250. Anything that would need rounding is refused."""
    match = _MONEY.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise Refused(400, f"{name} must be pounds as text, such as \"12.50\": "
                           "no commas and at most two decimal places")
    pence = int(match[1]) * 100 + int((match[2] or "").ljust(2, "0"))
    if pence == 0 and not allow_zero:
        raise Refused(400, f"{name} must be more than zero")
    return pence


def pounds(pence):
    """1250 -> '12.50'."""
    return f"{pence // 100}.{pence % 100:02d}"


def whole_number(value, name, lowest, highest):
    if type(value) is not int or not lowest <= value <= highest:
        raise Refused(400, f"{name} must be a whole number from {lowest} to {highest}")
    return value


def text(value, name, limit):
    """A required piece of text. It is returned exactly as sent."""
    if not isinstance(value, str) or not value.strip():
        raise Refused(400, f"{name} is required")
    if len(value) > limit:
        raise Refused(400, f"{name} must be at most {limit} characters")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused(400, f"{name} contains characters that cannot be stored")
    return value


def a_date(value, name):
    if isinstance(value, str) and _DATE.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise Refused(400, f"{name} must be a date such as 2027-01-09")


def email(value):
    address = value.strip() if isinstance(value, str) else ""
    if len(address) > 254 or not _EMAIL.fullmatch(address):
        raise Refused(400, "a valid email address is required")
    text(address, "email", 254)
    return address


def email_key(address):
    """Capital letters make no difference to who an address belongs to."""
    return address.strip().casefold()


def person_name(value):
    name = text(value, "name", 100).strip()
    if not name.isprintable():
        raise Refused(400, "name must be on one line")
    return name


def flag(value, name):
    if not isinstance(value, bool):
        raise Refused(400, f"{name} must be true or false")
    return value

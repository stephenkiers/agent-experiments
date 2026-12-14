"""Errors and input checking shared by the rest of the service."""
import re
from datetime import date
from decimal import Decimal


class Refused(Exception):
    """A call we turn down. Becomes a JSON reply with a 4xx status."""

    def __init__(self, status, message, **extra):
        super().__init__(message)
        self.status = status
        self.body = {"error": message, **extra}


def text_field(body, name, max_length=2000, required=True):
    """A string from the request body. Kept as sent; blank counts as missing."""
    value = body.get(name)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise Refused(400, f"'{name}' is required")
        return None
    if not isinstance(value, str):
        raise Refused(400, f"'{name}' must be text")
    if len(value) > max_length:
        raise Refused(400, f"'{name}' is too long (at most {max_length} characters)")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise Refused(400, f"'{name}' is not valid text")
    return value


def parse_money(value, name):
    """Pounds as a string ("12.50") to a whole number of pence."""
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,7}(\.[0-9]{1,2})?", value):
        raise Refused(400, f"'{name}' must be pounds as a string, for example \"12.50\"")
    return int(Decimal(value) * 100)


def format_money(pence):
    return f"{pence // 100}.{pence % 100:02d}"


def parse_date(value, name):
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise Refused(400, f"'{name}' must be a date like 2027-01-09")

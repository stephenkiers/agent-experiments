"""Small things used everywhere: refusals, input checking, money and time."""
import re
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


class Refused(Exception):
    """A call we turn down. Becomes a 4xx reply with a JSON body."""

    def __init__(self, status, message, **extra):
        super().__init__(message)
        self.status = status
        self.body = {"error": message, **extra}


def text(data, field, max_length, one_line=False):
    """A required, non-blank string from a request body, returned as sent."""
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise Refused(400, f"'{field}' is required")
    if len(value) > max_length:
        raise Refused(400, f"'{field}' is longer than {max_length} characters")
    if any("\ud800" <= c <= "\udfff" for c in value):
        raise Refused(400, f"'{field}' is not valid text")
    if one_line and not value.isprintable():
        raise Refused(400, f"'{field}' must be a single line of plain text")
    return value


def flag(data, field, default=False):
    value = data.get(field, default)
    if not isinstance(value, bool):
        raise Refused(400, f"'{field}' must be true or false")
    return value


def pence(value, field):
    """'12.50' -> 1250. Money is held in whole pence, never as a float."""
    match = re.fullmatch(r"([0-9]{1,7})(?:\.([0-9]{1,2}))?", value) if isinstance(value, str) else None
    if not match:
        raise Refused(400, f"'{field}' must be pounds written as a string, like \"12.50\"")
    return int(match[1]) * 100 + int((match[2] or "").ljust(2, "0"))


def pounds(amount_in_pence):
    return f"{amount_in_pence // 100}.{amount_in_pence % 100:02d}"


def parse_date(value, field):
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise Refused(400, f"'{field}' must be a date like 2027-01-09")


def stamp(moment):
    """A UTC time as text. These sort in time order."""
    return moment.astimezone(timezone.utc).strftime(TIME_FORMAT)


def parse_stamp(value):
    return datetime.strptime(value, TIME_FORMAT).replace(tzinfo=timezone.utc)


def uk_date(moment):
    """The calendar day in Britain, which is what members mean by 'today'."""
    return moment.astimezone(UK).date()

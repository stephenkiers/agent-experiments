"""Parsing and writing times. Everything stored or sent over the API is UTC ISO 8601."""
from datetime import datetime, timezone

UTC = timezone.utc
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def parse_time(text):
    """Parse an ISO 8601 string into an aware UTC datetime. Raises ValueError."""
    if not isinstance(text, str):
        raise ValueError("not a string")
    text = text.strip()
    if text[-1:] in ("Z", "z"):
        text = text[:-1] + "+00:00"
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def format_time(value):
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def human_time(value, zone):
    """'Saturday 1 May 2027 at 09:00' in the club's time zone (24-hour clock)."""
    local = value.astimezone(zone)
    return (f"{WEEKDAYS[local.weekday()]} {local.day} {MONTHS[local.month - 1]} "
            f"{local.year} at {local:%H:%M}")

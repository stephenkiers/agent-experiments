"""The clock, and how times are read, stored and written for people.

Times are stored as UTC strings like ``2027-05-01T08:00:00Z`` (so they sort as
text) and shown to people in the club's own time zone.
"""
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def parse(text):
    """Read an ISO 8601 time; a time without an offset is taken as UTC."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).replace(microsecond=0)


def stamp(value):
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def friendly(value, zone):
    """For example ``Sat 15 May 2027 at 10:00``."""
    local = value.astimezone(zone)
    return (f"{DAYS[local.weekday()]} {local.day} {MONTHS[local.month - 1]} "
            f"{local.year} at {local:%H:%M}")


def reminder_time(starts_at, days, hour, zone):
    day = starts_at.astimezone(zone).date() - timedelta(days=days)
    return datetime.combine(day, time(hour), tzinfo=zone).astimezone(timezone.utc)


class Clock:
    """The real time, unless ``DATA_DIR/now.txt`` says otherwise."""

    def __init__(self, data_dir):
        self._file = Path(data_dir) / "now.txt"
        self._last_read = None

    def now(self):
        try:
            text = self._file.read_text()
        except FileNotFoundError:
            self._last_read = None
            return datetime.now(timezone.utc).replace(microsecond=0)
        try:
            self._last_read = parse(text)
        except ValueError:
            # Probably caught half-way through being rewritten.
            if self._last_read is None:
                raise
        return self._last_read

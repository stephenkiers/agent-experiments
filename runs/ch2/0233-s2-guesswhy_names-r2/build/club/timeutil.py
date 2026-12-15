"""Time parsing and formatting, and the clock."""

import os
from datetime import datetime, timezone

from .errors import bad_input

UTC = timezone.utc


def parse_time(value, what="time"):
    """Parse an ISO 8601 string into an aware UTC datetime, or refuse with 400."""
    if not isinstance(value, str) or not value.strip():
        raise bad_input("The %s must be given as an ISO 8601 date and time, for example 2027-05-01T08:00:00Z." % what)
    text = value.strip()
    if text[-1] in "zZ":
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        raise bad_input("The %s must be given as an ISO 8601 date and time, for example 2027-05-01T08:00:00Z." % what)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def to_iso(dt):
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Current time: DATA_DIR/now.txt when it is readable, else the machine clock."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                return parse_time(f.read(), "clock time")
        except Exception:  # a missing or garbled clock file must not stop the service
            return datetime.now(UTC)

"""Time: ISO 8601 parsing, formatting, and the server's clock.

The clock is the real time unless DATA_DIR/now.txt exists. When it exists, the
time written in it is the current time, and it is read again every time it is
needed, so the tests can move time by rewriting that file.
"""

import os
from datetime import datetime, timezone

UTC = timezone.utc
NOW_FILE = "now.txt"


def parse_time(text):
    """Parse an ISO 8601 time into an aware UTC datetime. A time with no zone is taken as UTC."""
    if not isinstance(text, str):
        raise ValueError("a time must be written as text")
    value = text.strip()
    if value[-1:] in ("Z", "z"):
        value = value[:-1] + "+00:00"
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def format_time(moment):
    """Write an aware datetime as the UTC form the API uses, e.g. 2027-05-01T08:00:00Z."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Gives the current time, honouring DATA_DIR/now.txt when it exists."""

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, NOW_FILE)

    def now(self):
        """Return the current time as an aware UTC datetime.

        Raises ValueError if now.txt exists but does not hold a valid time.
        """
        if os.path.exists(self._path):
            with open(self._path, encoding="utf-8") as handle:
                return parse_time(handle.read())
        return datetime.now(UTC)

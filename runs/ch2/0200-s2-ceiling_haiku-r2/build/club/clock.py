"""Time handling: ISO 8601 parsing and formatting, and the club clock."""

import os
from datetime import datetime, timezone

from .errors import ClockError

CLOCK_FILE = "now.txt"


def parse_time(text):
    """Parse an ISO 8601 time into an aware UTC datetime. A time with no zone is taken as UTC."""
    value = text.strip()
    if value[-1:] in ("Z", "z"):
        value = value[:-1] + "+00:00"
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def format_time(moment):
    """Format a datetime as ISO 8601 UTC to the second, for example 2027-05-01T08:00:00Z."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """The current time.

    If DATA_DIR/now.txt exists, the time written in it is the time. The file is read on every
    call, so rewriting it moves the clock at once. Otherwise the real time is used.
    """

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, CLOCK_FILE)

    def now(self):
        if not os.path.exists(self._path):
            return datetime.now(timezone.utc).replace(microsecond=0)
        try:
            with open(self._path, encoding="utf-8") as handle:
                return parse_time(handle.read())
        except (OSError, ValueError) as exc:
            raise ClockError(f"{CLOCK_FILE} cannot be read: {exc}") from exc

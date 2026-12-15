"""Times: reading and writing ISO 8601 in UTC, and the clock (which the tests can move)."""

import logging
import os
from datetime import datetime, timezone

UTC = timezone.utc
CLOCK_FILE = "now.txt"

log = logging.getLogger("walkclub.clock")


def parse_time(text):
    """Parse an ISO 8601 time to an aware UTC datetime. A time with no zone is taken as UTC.

    Raises ValueError if the text is not a time.
    """
    value = text.strip()
    if value[-1:] in ("Z", "z"):
        value = value[:-1] + "+00:00"
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def format_time(when):
    """The stored and returned form of a time, e.g. 2027-05-01T08:00:00Z."""
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """The current time: whatever DATA_DIR/now.txt says, if that file exists, else the real time.

    The file is read on every call, so rewriting it moves the clock at once.
    """

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, CLOCK_FILE)
        self._last_bad = None

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                text = handle.read().strip()
        except FileNotFoundError:
            return datetime.now(UTC)
        try:
            when = parse_time(text)
        except ValueError:
            if text != self._last_bad:  # say so once, not on every read
                self._last_bad = text
                log.warning("%s does not hold an ISO 8601 time (%r); using the real time.", CLOCK_FILE, text)
            return datetime.now(UTC)
        self._last_bad = None
        return when

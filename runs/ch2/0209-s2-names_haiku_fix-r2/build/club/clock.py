"""Time: ISO 8601 parsing and formatting, and the clock the tests can move.

If DATA_DIR/now.txt exists, the time written in it is the current time. It is
read on every call, so rewriting that file moves the clock.
"""

import logging
import os
from datetime import datetime, timezone

UTC = timezone.utc
log = logging.getLogger("club")


def parse_time(text):
    """Return the UTC datetime for an ISO 8601 string that carries a time zone.

    Raises ValueError for anything else, including a time with no zone.
    """
    if not isinstance(text, str):
        raise ValueError("the time must be text")
    value = text.strip()
    if value[-1:] in ("Z", "z"):
        value = value[:-1] + "+00:00"
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        raise ValueError("the time needs a time zone, such as Z")
    return moment.astimezone(UTC)


def format_time(moment):
    """Write a datetime as the contract's UTC form, e.g. 2027-05-01T08:00:00Z."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Gives the current time, honouring DATA_DIR/now.txt when it exists."""

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                text = handle.read()
        except FileNotFoundError:
            return datetime.now(UTC)
        except OSError as exc:
            log.error("now.txt could not be read (%s); using the real clock", exc)
            return datetime.now(UTC)
        try:
            return parse_time(text)
        except ValueError as exc:
            log.error("now.txt does not hold a valid time (%s); using the real clock", exc)
            return datetime.now(UTC)

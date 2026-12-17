"""The current time, and parsing/formatting of ISO 8601 times.

If DATA_DIR/now.txt exists, its contents are the current time. The file is
read afresh every time, so tests (or an organiser rehearsing a trip) can move
the clock by rewriting it.
"""

import logging
import os
from datetime import datetime, timezone

log = logging.getLogger(__name__)


def parse_time(text):
    """Parse an ISO 8601 time into an aware UTC datetime. Raises ValueError."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("not a time")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)  # times without a zone are UTC
    return value.astimezone(timezone.utc)


def format_time(value):
    """Format an aware datetime as e.g. 2027-05-01T08:00:00Z."""
    value = value.astimezone(timezone.utc)
    if value.microsecond:
        return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir):
        self.override_path = os.path.join(data_dir, "now.txt")

    def now(self):
        try:
            with open(self.override_path, encoding="utf-8") as f:
                text = f.read()
        except FileNotFoundError:
            return datetime.now(timezone.utc)
        except OSError as e:
            log.warning("could not read %s: %s", self.override_path, e)
            return datetime.now(timezone.utc)
        try:
            return parse_time(text)
        except ValueError:
            # Possibly caught mid-rewrite; real time is the safest fallback.
            log.warning("ignoring unreadable time in %s: %r", self.override_path, text)
            return datetime.now(timezone.utc)

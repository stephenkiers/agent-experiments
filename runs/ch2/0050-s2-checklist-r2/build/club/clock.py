"""The current time, and conversion between the forms times take.

Times are stored as UTC text in one fixed format, so they sort correctly.
"""

import time
from datetime import datetime, timezone

FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def now(override_file):
    """The current UTC time, or the time written in `override_file` if it exists."""
    for attempt in range(5):
        try:
            return parse(override_file.read_text(encoding="utf-8").strip(), timezone.utc)
        except FileNotFoundError:
            return datetime.now(timezone.utc).replace(microsecond=0)
        except ValueError:
            # The file may be half-way through being rewritten.  Never fall back
            # to the real time: that could send reminders that are not due.
            if attempt == 4:
                raise
            time.sleep(0.02)


def parse(text, assumed_zone):
    """Read an ISO 8601 time.  One with no offset is taken to be in `assumed_zone`."""
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        value = value.replace(tzinfo=assumed_zone)
    if not 1900 <= value.year <= 9000:
        raise ValueError("year out of range")
    return value.astimezone(timezone.utc).replace(microsecond=0)


def stored(value):
    return value.astimezone(timezone.utc).strftime(FORMAT)


def from_stored(text):
    return datetime.strptime(text, FORMAT).replace(tzinfo=timezone.utc)

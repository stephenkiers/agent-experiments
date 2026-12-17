"""Time handling.

All times are stored and returned as UTC strings like ``2027-05-01T08:00:00Z``.
Strings in that one format sort in time order, which the database relies on.

If ``DATA_DIR/now.txt`` exists, the time written in it is "now". It is read
afresh every time, so the tests can move the clock by rewriting the file.
"""

import datetime as dt
import os

UTC = dt.timezone.utc


def parse_time(text):
    """Parse an ISO 8601 time. Raises ValueError if it isn't one.

    A time without a zone is taken to be UTC.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("not a time")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    value = dt.datetime.fromisoformat(text)
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def format_time(value):
    """Format a datetime as the stored UTC string (whole seconds)."""
    return value.astimezone(UTC).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def normalise_time(text):
    """Turn any accepted ISO 8601 string into the stored UTC form."""
    return format_time(parse_time(text))


class Clock:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                text = f.read().strip()
        except FileNotFoundError:
            text = ""
        except OSError:
            text = ""
        if text:
            try:
                return parse_time(text).replace(microsecond=0)
            except ValueError:
                # A half-written file: fall back to the real time this once.
                pass
        return dt.datetime.now(UTC).replace(microsecond=0)

    def now_str(self):
        return format_time(self.now())

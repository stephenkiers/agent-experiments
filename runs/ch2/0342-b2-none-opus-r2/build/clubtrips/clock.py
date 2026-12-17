"""The current time, and conversion between datetimes and ISO 8601 text.

If DATA_DIR/now.txt exists, the time written in it is "now". It is read
afresh every time, so tests (or a curious organiser) can move the clock by
rewriting the file.
"""

from datetime import datetime, timezone
from pathlib import Path


def parse_time(text):
    """Parse an ISO 8601 timestamp. Times without a zone are taken as UTC.

    Raises ValueError if the text is not a valid timestamp.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("not a timestamp")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def format_time(value):
    """Format a datetime as ISO 8601 UTC, e.g. 2027-05-01T08:00:00Z."""
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir):
        self._override = Path(data_dir) / "now.txt"

    def now(self):
        try:
            text = self._override.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            text = ""
        if text:
            try:
                return parse_time(text)
            except ValueError:
                pass  # An unreadable override is ignored rather than fatal.
        return datetime.now(timezone.utc)

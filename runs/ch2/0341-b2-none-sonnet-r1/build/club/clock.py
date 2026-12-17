"""The current time, and the one text format used for times everywhere.

Times are stored and returned as "YYYY-MM-DDTHH:MM:SSZ", so that comparing the
strings compares the times.
"""
import time
from datetime import datetime, timezone


def parse_time(text):
    """Read an ISO 8601 time with a zone. Raises ValueError if it is not one."""
    if not isinstance(text, str) or "T" not in text:
        raise ValueError("not an ISO 8601 time")
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("time has no zone")
    try:
        return moment.astimezone(timezone.utc).replace(microsecond=0)
    except OverflowError:
        raise ValueError("time out of range") from None


def format_time(moment):
    return moment.astimezone(timezone.utc).replace(tzinfo=None, microsecond=0).isoformat() + "Z"


def describe_time(text):
    """A stored time as a person would read it in an email."""
    moment = parse_time(text)
    return f"{moment:%A} {moment.day} {moment:%B %Y} at {moment:%H:%M} UTC"


class Clock:
    """The system clock, unless DATA_DIR/now.txt says otherwise."""

    def __init__(self, data_dir):
        self._override = data_dir / "now.txt"

    def now(self):
        for attempt in range(5):
            try:
                return parse_time(self._override.read_text().strip())
            except FileNotFoundError:
                return datetime.now(timezone.utc)
            except ValueError:
                # Most likely caught halfway through being rewritten.
                if attempt == 4:
                    raise
                time.sleep(0.02)

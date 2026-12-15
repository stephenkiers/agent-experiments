"""The service's idea of "now", and ISO 8601 helpers.

If DATA_DIR/now.txt exists its content is the current time. It is re-read on every call because
the tests move the clock by rewriting it. A half-written file keeps the last good value.
"""
import os
from datetime import datetime, timezone

UTC = timezone.utc


def parse_time(value):
    """Parse an ISO 8601 string into an aware UTC datetime, or return None."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def format_time(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_good = None

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                parsed = parse_time(handle.read())
        except OSError:
            return datetime.now(UTC)
        if parsed is not None:
            self._last_good = parsed
        return self._last_good or datetime.now(UTC)

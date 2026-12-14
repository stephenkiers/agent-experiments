"""The current time, and how times are read and written. Times are UTC epoch seconds."""

import time
from datetime import datetime, timezone


def parse(text):
    """Read an ISO 8601 time such as 2027-05-01T08:00:00Z."""
    moment = datetime.fromisoformat(text.strip())
    if moment.tzinfo is None:
        raise ValueError("a time needs a zone, for example 2027-05-01T08:00:00Z")
    return moment.timestamp()


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise."""

    def __init__(self, data_dir):
        self._file = data_dir / "now.txt"
        self._last_read = None

    def now(self):
        try:
            text = self._file.read_text(encoding="utf-8")
        except FileNotFoundError:
            return time.time()
        try:
            self._last_read = parse(text)
        except ValueError:
            # Probably caught half-way through being rewritten. Falling back to
            # real time could set off reminders, so keep the last good value.
            if self._last_read is None:
                raise
        return self._last_read

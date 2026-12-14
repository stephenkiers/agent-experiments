"""The current time, and conversions. Times are stored as whole seconds since 1970, UTC."""
import os
import time
from datetime import datetime, timezone

HOUR = 3600
DAY = 24 * HOUR


def parse(text):
    """ISO 8601 to epoch seconds. A time without an offset is taken as UTC."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    if not 1970 <= moment.year <= 9000:
        raise ValueError("year out of range")
    return int(moment.timestamp())


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                text = handle.read()
        except FileNotFoundError:
            return int(time.time())
        try:
            self._last_read = parse(text)
        except ValueError:
            # Probably caught half way through being rewritten. Falling back to
            # the real time could send mail early, so keep the last good value.
            if self._last_read is None:
                raise
        return self._last_read

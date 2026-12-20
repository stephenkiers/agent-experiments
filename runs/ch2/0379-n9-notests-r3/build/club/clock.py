"""The current time, and conversion between ISO 8601 text and seconds since 1970."""

import os
import time
from datetime import datetime, timezone


def parse_time(text):
    """Seconds since 1970 for an ISO 8601 time (UTC unless it says otherwise)."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    if not 1970 <= moment.year <= 9000:
        raise ValueError("year out of range")
    return int(moment.timestamp())


def format_utc(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Real time, unless DATA_DIR/now.txt says what time it is."""

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as file:
                self._last_read = parse_time(file.read())
        except FileNotFoundError:
            self._last_read = None
        except (OSError, ValueError):
            pass  # Caught half-way through being rewritten: keep the previous value.
        return int(time.time()) if self._last_read is None else self._last_read

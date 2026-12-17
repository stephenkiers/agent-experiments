"""The current time (which DATA_DIR/now.txt can override) and time formats.

Times are stored and returned as UTC strings like 2027-05-01T08:00:00Z, which
sort correctly as text. People are shown club time.
"""
import os
from datetime import datetime, timezone

FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def parse(text):
    """An aware UTC datetime from ISO 8601 text; ValueError if it isn't one."""
    if not isinstance(text, str) or "T" not in text:
        raise ValueError("not an ISO 8601 time")
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("the time has no time zone")
    if not 1970 <= moment.year < 9000:
        raise ValueError("the year is out of range")
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def text(moment):
    return moment.astimezone(timezone.utc).strftime(FORMAT)


class Clock:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                self._last_read = parse(handle.read().strip())
            return self._last_read
        except FileNotFoundError:
            self._last_read = None
        except (OSError, ValueError):
            # Probably caught halfway through being rewritten.
            if self._last_read:
                return self._last_read
        return datetime.now(timezone.utc).replace(microsecond=0)

"""The current time, and the three ways a time is written.

Inside the program every time is an aware UTC datetime. It is stored as
"2027-05-01T08:00:00Z" and shown to people in the club's own time zone.
"""
import os
import time
from datetime import datetime, timezone


def parse(text, zone=timezone.utc):
    """Read an ISO 8601 time. One with no offset is taken to be in `zone`."""
    value = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if value.tzinfo is None:
        value = value.replace(tzinfo=zone)
    value = value.astimezone(timezone.utc).replace(microsecond=0)
    if not 1970 <= value.year <= 9000:
        raise ValueError("year out of range")
    return value


def stored(value):
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir, zone):
        self.path = os.path.join(data_dir, "now.txt")
        self.zone = zone
        self._last = None

    def now(self):
        """DATA_DIR/now.txt if it exists (read afresh every time), else real time."""
        for attempt in range(5):
            try:
                with open(self.path, encoding="utf-8") as f:
                    self._last = parse(f.read())
                return self._last
            except FileNotFoundError:
                return datetime.now(timezone.utc).replace(microsecond=0)
            except ValueError:
                time.sleep(0.01)  # probably caught half-way through being rewritten
        if self._last is None:
            raise RuntimeError(f"{self.path} does not hold a time")
        return self._last

    def local(self, text):
        """A stored time, as ISO 8601 in the club's zone (for API replies)."""
        return parse(text).astimezone(self.zone).isoformat()

    def words(self, value):
        """A time as written in mail, e.g. "Saturday 1 May 2027 at 09:00"."""
        local = value.astimezone(self.zone)
        return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"

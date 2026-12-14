"""The current time, and the ways times are read and written.

Times are held as whole seconds since 1970 (UTC) everywhere inside the service.
"""

import os
from datetime import datetime, time, timedelta, timezone


class Clock:
    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        """The time in DATA_DIR/now.txt if there is one (used by tests), else the real time."""
        try:
            with open(self._path, encoding="utf-8") as handle:
                self._last_read = parse_time(handle.read().strip())
        except FileNotFoundError:
            self._last_read = None
        except ValueError:
            pass  # probably caught half-written: keep the previous reading
        if self._last_read is None:
            return int(datetime.now(timezone.utc).timestamp())
        return self._last_read


def parse_time(text):
    """ISO 8601 with a zone, e.g. 2027-05-01T08:00:00Z. Raises ValueError."""
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("the time has no time zone")
    return int(moment.timestamp())


def iso(seconds):
    if seconds is None:
        return None
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def readable(seconds, zone):
    """A time as members see it, in the club's own time zone."""
    local = datetime.fromtimestamp(seconds, zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def reminder_time(starts_at, days_before, hour, zone):
    day = datetime.fromtimestamp(starts_at, zone).date() - timedelta(days=days_before)
    return int(datetime.combine(day, time(hour), zone).timestamp())

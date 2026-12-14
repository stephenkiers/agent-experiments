"""The current time, and how times are read and written.

Inside the program a time is a number of seconds since 1970 (UTC).
"""

import os
import time
from datetime import datetime, timedelta, timezone

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")


def parse(text):
    """Read an ISO 8601 time that says which zone it is in. Raises ValueError."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    value = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("time has no zone")
    try:
        return int(value.timestamp())
    except OverflowError as error:
        raise ValueError("time out of range") from error


def iso(seconds):
    if seconds is None:
        return None
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Reads DATA_DIR/now.txt afresh each time, if it is there."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last = None

    def now(self):
        # The file may be caught half written, so try a few times.
        for _ in range(5):
            try:
                with open(self.path, encoding="utf-8") as handle:
                    self._last = parse(handle.read())
                return self._last
            except FileNotFoundError:
                return int(time.time())
            except ValueError:
                time.sleep(0.01)
        if self._last is None:
            raise RuntimeError("now.txt does not hold a time such as 2027-05-01T08:00:00Z")
        return self._last


def local_text(seconds, zone):
    """For example 'Saturday 1 May 2027 at 09:00', in the club's own time."""
    value = datetime.fromtimestamp(seconds, zone)
    return (f"{DAYS[value.weekday()]} {value.day} {MONTHS[value.month - 1]} "
            f"{value.year} at {value:%H:%M}")


def reminder_due(starts_at, days, hour, zone):
    """`hour`:00 club time, `days` calendar days before the day of the trip."""
    day = datetime.fromtimestamp(starts_at, zone).date() - timedelta(days=days)
    return int(datetime(day.year, day.month, day.day, hour, tzinfo=zone).timestamp())

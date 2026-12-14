"""Time. Everything is held as whole seconds since 1970, UTC."""

import os
import time
from datetime import datetime, timedelta, timezone


def parse(text):
    """An ISO 8601 time with its zone, as seconds. Raises ValueError."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("the time zone is missing")
    return int(moment.timestamp())


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def spoken(seconds, zone):
    """For emails: 'Saturday 6 February 2027 at 10:00', in the club's time."""
    local = datetime.fromtimestamp(seconds, zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def reminder_time(starts_at, days, hour, zone):
    """`hour`:00 club time, `days` calendar days before the trip's date."""
    date = datetime.fromtimestamp(starts_at, zone).date() - timedelta(days=days)
    return int(datetime(date.year, date.month, date.day, hour, tzinfo=zone).timestamp())


class Clock:
    """The real time, unless DATA_DIR/now.txt says otherwise."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self.last_read = None

    def now(self):
        if not os.path.exists(self.path):
            return int(time.time())
        try:
            with open(self.path, encoding="utf-8") as handle:
                self.last_read = parse(handle.read())
        except (OSError, ValueError):
            # Caught half-written: keep the last good value rather than jump to real time.
            if self.last_read is None:
                raise
        return self.last_read

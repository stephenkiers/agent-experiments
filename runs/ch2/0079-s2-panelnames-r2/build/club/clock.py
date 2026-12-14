"""The current time, and the ways times are written.

Times are held as seconds since the epoch. DATA_DIR/now.txt, when present,
overrides the real clock (the tests use it).
"""
import math
import os
import time
from datetime import datetime, timedelta, timezone


def parse(text):
    """An ISO 8601 time as epoch seconds. A time with no zone is taken as UTC."""
    if not isinstance(text, str) or "T" not in text:
        raise ValueError("not an ISO 8601 time")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return math.floor(moment.timestamp())


def iso(stamp):
    return datetime.fromtimestamp(stamp, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_text(stamp, zone):
    """A time as written in emails, in the club's own zone."""
    moment = datetime.fromtimestamp(stamp, zone)
    return f"{moment:%A} {moment.day} {moment:%B %Y} at {moment:%H:%M}"


def reminder_time(starts_at, zone, days, hour):
    """`hour`:00 club time, `days` calendar days before the day of the trip."""
    day = datetime.fromtimestamp(starts_at, zone).date() - timedelta(days=days)
    return datetime(day.year, day.month, day.day, hour, tzinfo=zone).timestamp()


class Clock:
    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                self._last_read = parse(handle.read().strip())
        except FileNotFoundError:
            return math.floor(time.time())
        except (OSError, ValueError):
            # Probably caught half-way through being rewritten.
            if self._last_read is None:
                return math.floor(time.time())
        return self._last_read

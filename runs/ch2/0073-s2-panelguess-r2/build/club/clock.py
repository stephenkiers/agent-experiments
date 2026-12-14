"""The current time, and conversions between stored seconds, ISO 8601 and club time.

Times are stored as whole seconds since the epoch (UTC).
"""
import os
import time
from datetime import datetime, timedelta, timezone


def parse_iso(text):
    """Seconds since the epoch, or ValueError. The text must say its UTC offset (e.g. Z)."""
    if not isinstance(text, str) or "T" not in text:
        raise ValueError("not an ISO 8601 date and time")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("no time zone given")
    try:
        return int(moment.timestamp())
    except OverflowError as error:
        raise ValueError("date out of range") from error


def to_iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Real time, unless DATA_DIR/now.txt exists (used by tests to move the clock)."""

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as file:
                self._last_read = parse_iso(file.read().strip())
        except FileNotFoundError:
            self._last_read = None
        except (OSError, ValueError):
            pass  # probably caught half-written: keep the last good value
        return int(time.time()) if self._last_read is None else self._last_read


def local(seconds, zone):
    return datetime.fromtimestamp(seconds, zone)


def describe(seconds, zone):
    """A time as people read it, in club time: 'Saturday 1 May 2027 at 09:00'."""
    moment = local(seconds, zone)
    return f"{moment:%A} {moment.day} {moment:%B %Y} at {moment:%H:%M}"


def reminder_due(starts_at, zone, days_before, hour):
    """`hour`:00 club time, `days_before` days ahead of the trip's club-time date."""
    day = local(starts_at, zone).date() - timedelta(days=days_before)
    due = datetime(day.year, day.month, day.day, hour, tzinfo=zone).timestamp()
    if due >= starts_at:  # only possible with days_before = 0 and an early start
        due -= 24 * 3600
    return int(due)

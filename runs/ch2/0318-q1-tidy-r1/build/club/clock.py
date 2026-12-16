"""The current time, and turning times to and from text.

Times are stored as whole seconds since 1970 (UTC) and shown in the club's zone.
"""

import os
import time
from datetime import datetime, timedelta, timezone

HOUR = 3600


def parse_time(text, zone=timezone.utc):
    """ISO 8601 text to seconds. A time with no offset is read in `zone`."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    text = text.strip()
    if text[-1:] in ("Z", "z"):
        text = text[:-1] + "+00:00"
    if len(text) < 16:
        raise ValueError("a date and a time are needed")
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=zone)
    if not 1970 <= moment.year <= 9000:
        raise ValueError("year out of range")
    return int(moment.timestamp())


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                self._last_read = parse_time(handle.read())
        except FileNotFoundError:
            self._last_read = None
        except (OSError, ValueError):
            pass  # caught mid-rewrite: keep the last good reading
        return self._last_read if self._last_read is not None else int(time.time())


def iso(seconds, zone):
    return datetime.fromtimestamp(seconds, zone).isoformat()


def in_words(seconds, zone):
    moment = datetime.fromtimestamp(seconds, zone)
    return f"{moment:%A} {moment.day} {moment:%B %Y} at {moment:%H:%M}"


def days_before_at(seconds, days, hour, zone):
    """`hour`:00 club time, `days` calendar days before the date of `seconds`."""
    day = datetime.fromtimestamp(seconds, zone).date() - timedelta(days=days)
    return int(datetime(day.year, day.month, day.day, hour, tzinfo=zone).timestamp())

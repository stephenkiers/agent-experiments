"""The current time, and the formats times are written in. Times are held as UTC epoch seconds."""
import logging
import os
import time
from datetime import datetime, timedelta, timezone

HOUR = 3600
DAY = 24 * HOUR


class Clock:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        """The time in DATA_DIR/now.txt if that file exists, else the real time."""
        try:
            with open(self.path, encoding="utf-8") as f:
                text = f.read().strip()
        except FileNotFoundError:
            self._last_read = None
            return time.time()
        try:
            self._last_read = parse(text)
        except ValueError:
            # Most likely caught half way through being rewritten: keep the last good time.
            if self._last_read is None:
                logging.error("now.txt does not hold an ISO 8601 time: %r", text)
                return time.time()
        return self._last_read


def parse(text):
    """Epoch seconds for an ISO 8601 time. A time without a zone is taken to be UTC."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    if not 1970 <= moment.year <= 9000:
        raise ValueError("year out of range")
    return moment.timestamp()


def iso(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def club_time(epoch, zone):
    """How a time is written in emails, for example 'Saturday 1 May 2027 at 09:00'."""
    local = datetime.fromtimestamp(epoch, zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def reminder_time(starts_at, days, hour, zone):
    """`hour`:00 club time, `days` calendar days before the day of the trip."""
    day = datetime.fromtimestamp(starts_at, zone).date() - timedelta(days=days)
    return datetime(day.year, day.month, day.day, hour, tzinfo=zone).timestamp()

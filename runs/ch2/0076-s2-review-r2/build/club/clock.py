"""The current time, and converting times to and from text.

Inside the service a time is a whole number of seconds since 1970 (UTC). The API
speaks UTC; emails use the club's local time.
"""
import os
import time
from datetime import datetime, time as time_of_day, timedelta, timezone


def parse(text):
    """Read an ISO 8601 time. A time without a zone is taken to be UTC."""
    text = text.strip()
    if "T" not in text:
        raise ValueError("a date and a time are needed")
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"  # Python before 3.11 cannot read "Z"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return int(moment.timestamp())


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def friendly(seconds, zone):
    """For emails, e.g. "Monday 10 May 2027 at 09:00 BST"."""
    moment = datetime.fromtimestamp(seconds, zone)
    return f"{moment:%A} {moment.day} {moment:%B %Y at %H:%M %Z}"


def local_time_before(seconds, days, hour, zone):
    """`hour` o'clock, local time, on the date `days` before the given time."""
    date = datetime.fromtimestamp(seconds, zone).date() - timedelta(days=days)
    return int(datetime.combine(date, time_of_day(hour), tzinfo=zone).timestamp())


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise (used by the tests)."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as file:
                self._last_read = parse(file.read())
        except FileNotFoundError:
            return int(time.time())
        except ValueError:
            # Most likely caught half way through being rewritten. Falling back
            # to real time could send reminders at the wrong moment.
            if self._last_read is None:
                raise
        return self._last_read

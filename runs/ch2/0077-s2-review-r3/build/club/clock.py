"""The current time, and the formats times are exchanged in.

Inside the service a time is a whole number of seconds since the Unix epoch.
The API speaks UTC; emails speak the club's local time.
"""
import os
import re
import time
from datetime import datetime, timedelta, timezone

_ISO_8601 = re.compile(
    r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})", re.ASCII
)


def parse(text):
    """Turn ISO 8601 text with a time zone into epoch seconds, or raise ValueError."""
    if not isinstance(text, str) or not _ISO_8601.fullmatch(text):
        raise ValueError("expected a time such as 2027-05-01T08:00:00Z")
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return int(moment.astimezone(timezone.utc).timestamp())
    except OverflowError:
        raise ValueError("time out of range") from None


def to_iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_words(seconds, zone):
    """A time as written in emails, e.g. 'Saturday 1 May 2027 at 09:00 BST'."""
    moment = datetime.fromtimestamp(seconds, zone)
    return f"{moment:%A} {moment.day} {moment:%B %Y at %H:%M %Z}"


def days_before_at(seconds, days, hour, zone):
    """`hour`:00 local time, `days` calendar days before the given moment."""
    day = datetime.fromtimestamp(seconds, zone).date() - timedelta(days=days)
    return int(datetime(day.year, day.month, day.day, hour, tzinfo=zone).timestamp())


class Clock:
    """The real time, unless DATA_DIR/now.txt exists (used by the tests)."""

    def __init__(self, data_dir):
        self._override = os.path.join(data_dir, "now.txt")

    def now(self):
        # The file may be caught half-rewritten, so try a few times. Never fall back
        # to the real time while the file exists: that could send reminders wrongly.
        for attempt in range(5):
            try:
                with open(self._override, encoding="utf-8") as file:
                    return parse(file.read().strip())
            except FileNotFoundError:
                return int(time.time())
            except ValueError:
                if attempt == 4:
                    raise
                time.sleep(0.02)

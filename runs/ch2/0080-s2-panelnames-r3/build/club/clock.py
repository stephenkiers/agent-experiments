"""Time. Stored as whole seconds since 1970 (UTC); shown to people in the club's time zone."""
import os
import time
from datetime import datetime, timedelta, timezone

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


def parse_iso(text):
    """ISO 8601 to seconds. A time without an offset is taken as UTC."""
    text = text.strip()
    if text[-1:] in ("Z", "z"):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return int(moment.timestamp())


def to_iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def spoken(seconds, zone):
    """For example 'Saturday 1 May 2027 at 09:00', in the club's time zone."""
    t = datetime.fromtimestamp(seconds, zone)
    return f"{DAYS[t.weekday()]} {t.day} {MONTHS[t.month - 1]} {t.year} at {t:%H:%M}"


def reminder_time(starts_at, days_before, hour, zone):
    """`hour`:00 club time, `days_before` days before the trip's date, and always before the start."""
    day = datetime.fromtimestamp(starts_at, zone).date() - timedelta(days=days_before)
    while True:
        due = int(datetime(day.year, day.month, day.day, hour, tzinfo=zone).timestamp())
        if due < starts_at:
            return due
        day -= timedelta(days=1)


class Clock:
    """The current time, or the time written in DATA_DIR/now.txt if that file exists."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self.last_read = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                self.last_read = parse_iso(f.read())
        except FileNotFoundError:
            self.last_read = None
        except (OSError, ValueError):
            pass  # caught half-written: keep the last good value rather than jump to real time
        return self.last_read if self.last_read is not None else int(time.time())

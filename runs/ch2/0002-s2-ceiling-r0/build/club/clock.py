"""The current time, and how times are read and written.

Inside the service a time is a number of seconds since 1970 (UTC). Times are shown
in the club's own time zone.
"""

import time
from datetime import datetime, timedelta, timezone

_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_MONTHS = ("January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December")


class Clock:
    def __init__(self, override_path):
        self.override_path = override_path

    def now(self):
        """The time in DATA_DIR/now.txt if that file exists, otherwise the real time."""
        for attempt in range(5):
            try:
                with open(self.override_path, encoding="utf-8") as handle:
                    text = handle.read().strip()
            except FileNotFoundError:
                return time.time()
            try:
                return parse(text, timezone.utc)
            except ValueError:
                if attempt == 4:
                    raise
                time.sleep(0.02)  # the file may be half written


def parse(text, assume_zone):
    """Read an ISO 8601 time. Without an offset it is taken to be in `assume_zone`."""
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=assume_zone)
    seconds = moment.timestamp()
    # Keep well inside the range datetime can handle in any zone.
    if not 0 <= seconds < 200_000_000_000:
        raise ValueError("time out of range")
    return seconds


def iso(seconds, zone):
    return datetime.fromtimestamp(seconds, zone).isoformat(timespec="seconds")


def describe(seconds, zone):
    """For mail: 'Saturday 1 May 2027 at 09:00'."""
    moment = datetime.fromtimestamp(seconds, zone)
    return (f"{_DAYS[moment.weekday()]} {moment.day} {_MONTHS[moment.month - 1]} "
            f"{moment.year} at {moment:%H:%M}")


def days_before_at_hour(seconds, days, hour, zone):
    """`hour`:00 club time, `days` calendar days before the day of `seconds`."""
    day = datetime.fromtimestamp(seconds, zone).date() - timedelta(days=days)
    return datetime(day.year, day.month, day.day, hour, tzinfo=zone).timestamp()

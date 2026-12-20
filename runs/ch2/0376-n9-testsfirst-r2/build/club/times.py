"""Time. Stored as seconds since 1970 (UTC); shown in the club's time zone."""
import time
from datetime import datetime, timedelta, timezone

HOUR = 3600
DAY = 24 * HOUR
TOO_FAR = 200_000_000_000      # about year 8307; later dates can overflow in some time zones
_DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split()
_MONTHS = ("January February March April May June July August September October "
           "November December").split()


class Clock:
    """The real time, unless DATA_DIR/now.txt says otherwise."""

    def __init__(self, data_dir):
        self.path = data_dir / "now.txt"
        self.last = None

    def now(self):
        try:
            self.last = parse(self.path.read_text().strip())
        except FileNotFoundError:
            return int(time.time())
        except (OSError, ValueError):   # caught while being rewritten
            return self.last if self.last is not None else int(time.time())
        return self.last


def parse(text):
    """ISO 8601 to seconds. Raises ValueError. A time without a zone is taken as UTC."""
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    try:
        return int(moment.timestamp())
    except OverflowError:
        raise ValueError("time out of range")


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def spoken(seconds, zone):
    t = datetime.fromtimestamp(seconds, zone)
    return f"{_DAYS[t.weekday()]} {t.day} {_MONTHS[t.month - 1]} {t.year} at {t:%H:%M}"


def reminder_due(starts_at, days, hour, zone):
    """`hour` o'clock club time, `days` calendar days before the trip (and always before it)."""
    day = datetime.fromtimestamp(starts_at, zone).date() - timedelta(days=days)
    while True:
        due = int(datetime(day.year, day.month, day.day, hour, tzinfo=zone).timestamp())
        if due < starts_at:
            return due
        day -= timedelta(days=1)

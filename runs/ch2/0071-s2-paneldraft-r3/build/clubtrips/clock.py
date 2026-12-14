"""Time. Everything is stored as whole seconds since 1970 (UTC)."""
import time
from datetime import datetime, timedelta, timezone

HOUR = 3600
DAY = 24 * HOUR


def parse(text):
    """Read an ISO 8601 time that says its zone, e.g. 2027-05-01T08:00:00Z."""
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None or not 1970 <= moment.year < 2200:
        raise ValueError("time needs a zone and a sensible year")
    return int(moment.timestamp())


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """The real time, unless DATA_DIR/now.txt says otherwise (used by the tests)."""

    def __init__(self, data_dir, tz):
        self.path = data_dir / "now.txt"
        self.tz = tz
        self._last_good = None

    def now(self):
        for _ in range(5):
            try:
                self._last_good = parse(self.path.read_text())
                return self._last_good
            except FileNotFoundError:
                return int(time.time())
            except (OSError, ValueError):
                time.sleep(0.01)  # probably caught halfway through being rewritten
        if self._last_good is None:
            raise RuntimeError(f"cannot read a time from {self.path}")
        return self._last_good

    # Club-time formatting, for anything people read.

    def local(self, seconds):
        return datetime.fromtimestamp(seconds, self.tz)

    def short(self, seconds):
        return self.local(seconds).strftime("%Y-%m-%d %H:%M")

    def long(self, seconds):
        moment = self.local(seconds)
        return f"{moment:%A} {moment.day} {moment:%B %Y} at {moment:%H:%M}"

    def reminder_time(self, starts_at, days_before, hour):
        day = self.local(starts_at).date() - timedelta(days=days_before)
        due = int(datetime(day.year, day.month, day.day, hour, tzinfo=self.tz).timestamp())
        return min(due, starts_at - HOUR)

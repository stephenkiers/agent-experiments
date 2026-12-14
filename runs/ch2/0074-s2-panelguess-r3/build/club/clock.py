"""Current time and time formats. Times are held as whole UTC epoch seconds."""

import datetime as dt
import os
import time
import zoneinfo

UTC = dt.timezone.utc


def parse_iso(text):
    """Parse an ISO 8601 time with a zone, such as 2027-05-01T08:00:00Z."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = dt.datetime.fromisoformat(text)
    if moment.tzinfo is None or not 1970 <= moment.year <= 2200:
        raise ValueError("time needs a zone and a sensible year")
    return int(moment.timestamp())


def to_iso(seconds):
    return dt.datetime.fromtimestamp(seconds, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir, timezone):
        self.path = os.path.join(data_dir, "now.txt")
        self.zone = zoneinfo.ZoneInfo(timezone)
        self._last = None

    def now(self):
        # The file may be caught half-written, so retry before falling back.
        for _ in range(5):
            try:
                with open(self.path, encoding="utf-8") as f:
                    self._last = parse_iso(f.read())
                return self._last
            except FileNotFoundError:
                return int(time.time())
            except ValueError:
                time.sleep(0.02)
        if self._last is None:
            raise RuntimeError(f"cannot understand the time in {self.path}")
        return self._last

    def local(self, seconds):
        return dt.datetime.fromtimestamp(seconds, self.zone)

    def local_short(self, seconds):
        return self.local(seconds).strftime("%Y-%m-%d %H:%M")

    def local_long(self, seconds):
        """For emails, e.g. 'Saturday 1 May 2027 at 09:00'."""
        moment = self.local(seconds)
        return f"{moment:%A} {moment.day} {moment:%B %Y} at {moment:%H:%M}"

    def reminder_time(self, starts_at, days_before, hour):
        day = self.local(starts_at).date() - dt.timedelta(days=days_before)
        return int(dt.datetime.combine(day, dt.time(hour), self.zone).timestamp())

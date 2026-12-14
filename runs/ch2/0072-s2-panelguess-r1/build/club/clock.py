"""The current time, and how times are written. Inside the service a time is UTC epoch seconds."""
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path


def parse_iso(text):
    """'2027-05-01T08:00:00Z' -> epoch seconds. Raises ValueError without a time zone."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    value = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("no time zone")
    return int(value.timestamp())


def iso(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Real time, unless DATA_DIR/now.txt exists (used to test what happens later)."""

    def __init__(self, data_dir):
        self.path = Path(data_dir) / "now.txt"
        self.last_good = None

    def now(self):
        for _ in range(20):
            try:
                self.last_good = parse_iso(self.path.read_text())
                return self.last_good
            except FileNotFoundError:
                return int(time.time())
            except (ValueError, OverflowError):
                time.sleep(0.01)  # probably caught half way through being rewritten
        if self.last_good is None:
            raise RuntimeError(f"{self.path} does not contain an ISO 8601 UTC time")
        return self.last_good


class ClubTime:
    """Everything people read is in the club's own time zone."""

    def __init__(self, zone):
        self.zone = zone

    def short(self, epoch):
        return datetime.fromtimestamp(epoch, self.zone).strftime("%Y-%m-%d %H:%M")

    def long(self, epoch):
        d = datetime.fromtimestamp(epoch, self.zone)
        return f"{d:%A} {d.day} {d:%B %Y} at {d:%H:%M}"

    def reminder_due(self, starts_at, days_before, hour):
        day = datetime.fromtimestamp(starts_at, self.zone).date() - timedelta(days=days_before)
        return int(datetime(day.year, day.month, day.day, hour, tzinfo=self.zone).timestamp())

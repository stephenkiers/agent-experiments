"""Time. Everything is stored as UTC text like 2027-05-01T08:00:00Z, which sorts correctly."""
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def parse(text):
    """Read an ISO 8601 time that says its zone (Z or +00:00). Raises ValueError."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("time has no zone")
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def text(moment):
    return moment.astimezone(timezone.utc).strftime(FORMAT)


class Clock:
    """The real time, unless DATA_DIR/now.txt says otherwise (used by the tests)."""

    def __init__(self, data_dir):
        self.path = Path(data_dir) / "now.txt"
        self._last = None

    def now(self):
        for _ in range(20):
            try:
                written = self.path.read_text().strip()
            except FileNotFoundError:
                return datetime.now(timezone.utc).replace(microsecond=0)
            try:
                if not written.endswith("Z") and "+" not in written:
                    written += "Z"
                self._last = parse(written)
                return self._last
            except ValueError:
                # Probably caught halfway through being rewritten.
                if self._last:
                    return self._last
                time.sleep(0.05)
        raise RuntimeError(f"cannot read a time from {self.path}")


def local(moment, zone):
    """How a time is written for people: club time, 24-hour clock."""
    if isinstance(moment, str):
        moment = parse(moment)
    here = moment.astimezone(zone)
    return f"{here:%A} {here.day} {here:%B %Y} at {here:%H:%M}"


def reminder_due(starts_at, zone, days_before, hour):
    day = parse(starts_at).astimezone(zone).date() - timedelta(days=days_before)
    return datetime(day.year, day.month, day.day, hour, tzinfo=zone)

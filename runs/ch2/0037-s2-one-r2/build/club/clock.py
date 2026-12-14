"""The current time, and the one format we use for times.

All times are aware UTC datetimes in code and "2027-05-01T08:00:00Z" text in storage
and JSON. That text sorts in time order, so it can be compared in SQL.
"""
import time
from datetime import datetime, timezone

FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def to_text(moment):
    return moment.astimezone(timezone.utc).strftime(FORMAT)


def parse(text):
    """Parse ISO 8601 with a zone ("Z" or an offset). Raises ValueError otherwise."""
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("time has no time zone")
    return moment.astimezone(timezone.utc)


class Clock:
    """Real time, unless DATA_DIR/now.txt exists (used by the tests)."""

    def __init__(self, data_dir):
        self.path = data_dir / "now.txt"
        self.last_read = None

    def now(self):
        for attempt in range(5):
            try:
                self.last_read = parse(self.path.read_text(encoding="utf-8"))
                return self.last_read
            except FileNotFoundError:
                return datetime.now(timezone.utc)
            except ValueError:
                # Probably caught half way through being rewritten.
                time.sleep(0.01)
        if self.last_read:
            return self.last_read
        raise ValueError(f"cannot read the time in {self.path}")

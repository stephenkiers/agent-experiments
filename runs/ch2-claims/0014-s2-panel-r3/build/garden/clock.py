"""The current time, and UK local time.

If DATA_DIR/now.txt exists, the time written in it is "now" (used by tests).
"""
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")


class Clock:
    def __init__(self, data_dir):
        self.path = data_dir / "now.txt"

    def now(self):
        # now.txt may be caught half-rewritten, so try a few times. Never fall
        # back to the real time while the file exists.
        for attempt in range(20):
            try:
                text = self.path.read_text().strip()
            except FileNotFoundError:
                return datetime.now(timezone.utc)
            try:
                return parse_time(text)
            except ValueError:
                if attempt == 19:
                    raise
                time.sleep(0.01)


def parse_time(text):
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def format_time(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def uk_date(moment):
    """The date in the UK at this moment: what members mean by "today"."""
    return moment.astimezone(UK).date()

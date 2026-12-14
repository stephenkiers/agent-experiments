"""The current time (which DATA_DIR/now.txt can override) and UK calendar dates."""

import os
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")


def format_time(moment):
    """ISO 8601 in UTC to the second. These strings also sort in time order."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(text):
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def uk_date(moment):
    return moment.astimezone(UK).date()


class Clock:
    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_good = None

    def now(self):
        # Retry: the file may be caught half-way through being rewritten.
        for _ in range(5):
            try:
                with open(self._path, encoding="utf-8") as file:
                    self._last_good = parse_time(file.read())
                return self._last_good
            except FileNotFoundError:
                return datetime.now(timezone.utc)
            except ValueError:
                time.sleep(0.01)
        return self._last_good or datetime.now(timezone.utc)

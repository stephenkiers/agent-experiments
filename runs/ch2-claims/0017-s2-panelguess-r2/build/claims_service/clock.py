"""The current time. ``DATA_DIR/now.txt``, when present, overrides the real clock.

Times are kept in UTC. Anything about calendar days ("today", 18:00) uses UK time.
"""

import re
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")
_STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|\+00:00)")


class Clock:
    def __init__(self, data_dir):
        self._file = data_dir / "now.txt"
        self._last_good = None

    def now(self):
        # The file can be caught half-written, so retry before giving up on it.
        for _ in range(5):
            try:
                text = self._file.read_text().strip()
            except FileNotFoundError:
                return datetime.now(timezone.utc)
            if _STAMP.fullmatch(text):
                self._last_good = parse(text)
                return self._last_good
            time.sleep(0.01)
        if self._last_good is None:
            raise RuntimeError(f"{self._file} does not hold a UTC time")
        return self._last_good


def stamp(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def uk_date(moment):
    return moment.astimezone(UK).date()

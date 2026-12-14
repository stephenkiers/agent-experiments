"""The current time, which DATA_DIR/now.txt can override. Times are epoch seconds."""
import os
import re
import time
from datetime import datetime, timezone

_FULL_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d")


def parse(text):
    """Reads an ISO 8601 time. A time with no offset is taken to be UTC."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.timestamp()


def iso(stamp):
    return datetime.fromtimestamp(stamp, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last = None

    def now(self):
        for _ in range(50):
            try:
                with open(self.path) as handle:
                    text = handle.read().strip()
            except FileNotFoundError:
                return time.time()
            if _FULL_TIME.match(text):
                self._last = parse(text)
                return self._last
            # Caught while being rewritten: never fall back to the real time.
            if self._last is not None:
                return self._last
            time.sleep(0.02)
        raise ValueError("now.txt does not hold a time such as 2027-05-01T08:00:00Z")

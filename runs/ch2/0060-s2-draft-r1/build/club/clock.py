"""The current time, and conversion to and from ISO 8601.

Times are held as whole seconds since 1970 (UTC). If DATA_DIR/now.txt exists,
the time written in it is the current time.
"""

import os
import time
from datetime import datetime, timezone


def parse(text):
    """Read an ISO 8601 time; one without an offset is taken to be UTC."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return int(moment.timestamp())


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        # now.txt may be caught half-written, so retry and then keep the last good value.
        for _ in range(5):
            try:
                with open(self.path, encoding="utf-8") as handle:
                    self._last_read = parse(handle.read())
                return self._last_read
            except FileNotFoundError:
                return int(time.time())
            except ValueError:
                time.sleep(0.01)
        if self._last_read is not None:
            return self._last_read
        return int(time.time())

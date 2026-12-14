"""The current time, and conversion to and from the formats we use.

Times are held as seconds since the epoch (UTC). If DATA_DIR/now.txt exists, the
time written in it is "now"; it is read afresh every time.
"""
import re
import time
from datetime import datetime, timezone
from pathlib import Path

_FULL_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:?\d\d)?")


def parse(text):
    """ISO 8601 to epoch seconds. A time with no offset is UTC. Raises ValueError."""
    if not isinstance(text, str) or not _FULL_TIME.fullmatch(text.strip()):
        raise ValueError("not an ISO 8601 date and time")
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    if not 2000 <= moment.year <= 2200:
        raise ValueError("year out of range")
    return moment.timestamp()


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir):
        self._file = Path(data_dir) / "now.txt"
        self._last_good = None

    def now(self):
        # The file may be read halfway through being rewritten, so try again,
        # and fall back on the last good value rather than jump to real time.
        for _ in range(5):
            try:
                self._last_good = parse(self._file.read_text())
                return self._last_good
            except FileNotFoundError:
                self._last_good = None
                return time.time()
            except (OSError, ValueError):
                time.sleep(0.01)
        return self._last_good if self._last_good is not None else time.time()

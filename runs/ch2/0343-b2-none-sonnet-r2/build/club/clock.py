"""The current time, and the one text format used for times.

Times are held as whole seconds since the Unix epoch.
"""

import time
from datetime import datetime, timezone
from pathlib import Path


def parse(text):
    """Turn an ISO 8601 time with a zone into epoch seconds, or raise ValueError."""
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("time has no zone")
    return int(moment.timestamp())


def _utc(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc)


def iso(seconds):
    return _utc(seconds).strftime("%Y-%m-%dT%H:%M:%SZ")


def readable(seconds):
    moment = _utc(seconds)
    return f"{moment:%A} {moment.day} {moment:%B %Y, %H:%M} UTC"


class Clock:
    """Real time, unless DATA_DIR/now.txt exists (used for testing)."""

    def __init__(self, data_dir):
        self._override = Path(data_dir) / "now.txt"

    def now(self):
        # The file may be caught half-written, so give a bad read a few tries.
        for attempt in range(5):
            try:
                return parse(self._override.read_text().strip())
            except FileNotFoundError:
                return int(time.time())
            except ValueError:
                if attempt == 4:
                    raise
                time.sleep(0.02)

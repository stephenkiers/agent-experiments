"""The current time, and conversion to and from the text forms we use."""
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger("club")


def parse(text):
    """ISO 8601 text to a UTC timestamp. Times without a zone are taken as UTC."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.timestamp()


def iso(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Reads DATA_DIR/now.txt afresh each time, falling back to the system clock."""

    def __init__(self, data_dir):
        self.path = Path(data_dir) / "now.txt"
        self._last = None

    def now(self):
        try:
            self._last = parse(self.path.read_text())
        except FileNotFoundError:
            return time.time()
        except (OSError, ValueError):
            # Probably caught half-way through being written.
            log.warning("could not read %s", self.path)
            if self._last is None:
                return time.time()
        return self._last

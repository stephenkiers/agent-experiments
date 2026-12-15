"""The current time: DATA_DIR/now.txt if present (the tests move it), else the real clock."""
import logging
import os
from datetime import datetime

from .timeutil import UTC, parse_time

log = logging.getLogger("club.clock")


class Clock:
    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_good = None

    def now(self):
        # Read afresh every time. If the file exists but is unreadable at this instant (a test
        # may be halfway through rewriting it) keep the last good value rather than jumping.
        try:
            with open(self._path, encoding="utf-8") as handle:
                text = handle.read().strip()
        except FileNotFoundError:
            return datetime.now(UTC)
        except OSError:
            return self._last_good or datetime.now(UTC)
        try:
            self._last_good = parse_time(text)
        except ValueError:
            log.warning("now.txt does not hold a valid time: %r", text)
            return self._last_good or datetime.now(UTC)
        return self._last_good

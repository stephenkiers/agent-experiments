"""The current time, and the few calendar rules the group uses."""

import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")
_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def format_time(moment):
    return moment.astimezone(timezone.utc).strftime(_FORMAT)


def parse_time(text):
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise (used by the tests)."""

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                self._last_read = parse_time(handle.read())
        except FileNotFoundError:
            return datetime.now(timezone.utc)
        except ValueError:
            # The file was caught half written: keep the last good reading.
            if self._last_read is None:
                return datetime.now(timezone.utc)
        return self._last_read

    def today(self):
        """Today's date in the UK."""
        return self.now().astimezone(UK).date()

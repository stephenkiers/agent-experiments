"""The current time, and the one text format used to store and send times."""

import os
from datetime import datetime, timezone


def parse_time(text):
    """ISO 8601 with a zone ('Z' or an offset) to an aware UTC datetime."""
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("time has no zone")
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def format_time(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise (read afresh each call)."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                text = handle.read()
        except FileNotFoundError:
            return datetime.now(timezone.utc).replace(microsecond=0)
        try:
            self._last = parse_time(text)
        except ValueError:
            # Probably caught half way through being rewritten.
            if self._last is None:
                raise
        return self._last

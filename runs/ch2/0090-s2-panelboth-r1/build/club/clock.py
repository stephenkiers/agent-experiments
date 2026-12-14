"""The current time, and the one text format used to store and send times."""
import os
import time
from datetime import datetime, timezone


def parse(value):
    """An ISO 8601 time with a zone, as an aware UTC datetime. Raises ValueError."""
    if not isinstance(value, str):
        raise ValueError("not a time")
    value = value.strip()
    if value[-1:] in ("Z", "z"):
        value = value[:-1] + "+00:00"
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("the time has no zone")
    try:
        return parsed.astimezone(timezone.utc).replace(microsecond=0)
    except OverflowError:
        raise ValueError("the time is out of range")


def stamp(moment):
    """Stored times are all this shape, so they also sort and compare as text."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise. Read afresh on every call."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last = None

    def now(self):
        for attempt in range(5):
            try:
                with open(self.path, encoding="utf-8") as handle:
                    self._last = parse(handle.read())
                return self._last
            except FileNotFoundError:
                return datetime.now(timezone.utc).replace(microsecond=0)
            except ValueError:
                time.sleep(0.02)  # probably caught half-way through being rewritten
        if self._last is None:
            raise ValueError("cannot read the time in %s" % self.path)
        return self._last

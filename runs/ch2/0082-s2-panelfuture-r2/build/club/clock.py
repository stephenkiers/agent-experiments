"""The current time, and how times are read and written.

Times are held everywhere as UTC strings such as 2027-05-01T08:00:00Z, which
sort correctly as text. They are turned into club time only for people to read.
"""
import os
from datetime import datetime, timedelta, timezone

UTC = timezone.utc
FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def parse(text):
    """Read an ISO 8601 time that says which zone it is in. Raises ValueError."""
    if not isinstance(text, str):
        raise ValueError("a time must be text")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"  # fromisoformat only takes Z from 3.11
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("a time must end in Z or give an offset")
    return moment.astimezone(UTC).replace(microsecond=0)


def stamp(moment):
    return moment.astimezone(UTC).strftime(FORMAT)


def plus(text, **delta):
    return stamp(parse(text) + timedelta(**delta))


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise (used by tests)."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                self._last_read = stamp(parse(handle.read()))
        except FileNotFoundError:
            return stamp(datetime.now(UTC))
        except ValueError:
            # Caught half way through being rewritten: keep the last good time.
            if self._last_read is None:
                raise
        return self._last_read

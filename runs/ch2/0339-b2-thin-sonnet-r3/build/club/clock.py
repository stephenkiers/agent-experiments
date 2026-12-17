"""The current time, and the one text format used for times."""

import os
from datetime import datetime, timezone


def parse(text):
    """Read an ISO 8601 time. A time without an offset is taken to be UTC."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def stamp(value):
    """Format a time for storage and replies. Stamps sort in time order."""
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                self._last_read = parse(f.read())
        except FileNotFoundError:
            return datetime.now(timezone.utc)
        except ValueError:
            # Caught half-way through being rewritten: keep the previous time
            # rather than jumping to the real one.
            if self._last_read is None:
                raise
        return self._last_read

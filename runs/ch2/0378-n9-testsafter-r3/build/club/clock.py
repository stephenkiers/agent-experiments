"""The current time (or DATA_DIR/now.txt, for tests) and the ways times are written."""
import os
from datetime import datetime, timezone


def parse(text):
    """An ISO 8601 time with a zone, as an aware UTC datetime. Raises ValueError."""
    value = datetime.fromisoformat(text.strip())
    if value.tzinfo is None:
        raise ValueError("time has no zone")
    try:
        return value.astimezone(timezone.utc).replace(microsecond=0)
    except OverflowError as error:
        raise ValueError("time out of range") from error


def stamp(value):
    """The stored and returned form. These strings sort in time order."""
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                self._last_read = parse(handle.read())
        except FileNotFoundError:
            return datetime.now(timezone.utc).replace(microsecond=0)
        except (OSError, ValueError):
            # Probably caught halfway through being rewritten.
            if self._last_read is None:
                return datetime.now(timezone.utc).replace(microsecond=0)
        return self._last_read

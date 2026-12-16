"""The current time, and the one way times are read and written.

All times are held in UTC. DATA_DIR/now.txt, if present, overrides the real time.
"""
import re
from datetime import datetime, timezone
from pathlib import Path

_ISO = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:?\d\d)$")


def parse(text):
    """Turn an ISO 8601 time with a zone into a UTC datetime, or raise ValueError."""
    if not isinstance(text, str) or not _ISO.match(text):
        raise ValueError(f"not an ISO 8601 time with a time zone: {text!r}")
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    try:
        return moment.astimezone(timezone.utc).replace(microsecond=0)
    except OverflowError:
        raise ValueError("time out of range")


def stamp(moment):
    """The stored and displayed form. Stamps sort in time order as plain text."""
    return f"{moment.year:04d}-{moment:%m-%dT%H:%M:%S}Z"


class Clock:
    def __init__(self, data_dir):
        self._file = Path(data_dir) / "now.txt"
        self._last = None

    def now(self):
        try:
            text = self._file.read_text().strip()
        except FileNotFoundError:
            return datetime.now(timezone.utc).replace(microsecond=0)
        except OSError:
            text = ""
        try:
            self._last = parse(text)
        except ValueError:
            # Probably caught half-written: keep the last good value.
            if self._last is None:
                return datetime.now(timezone.utc).replace(microsecond=0)
        return self._last

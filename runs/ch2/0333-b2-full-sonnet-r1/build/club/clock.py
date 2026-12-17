"""The current time, and the ways times are written down.

Times are stored as UTC text ("2027-05-01T08:00:00Z"), which sorts correctly.
"""
import logging
import os
from datetime import datetime, timezone

UTC = timezone.utc


def stamp(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(text):
    """An ISO 8601 time that says which zone it is in. Raises ValueError otherwise."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    text = text.strip()
    if text[-1:] in ("Z", "z"):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("no time zone")
    return moment.astimezone(UTC).replace(microsecond=0)


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise (used by the tests)."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                self._last = parse(f.read())
        except FileNotFoundError:
            self._last = None
        except (OSError, ValueError):
            # Probably caught the file half written: keep the last good reading.
            if self._last is None:
                logging.warning("now.txt cannot be read; using the real time")
        return self._last or datetime.now(UTC).replace(microsecond=0)

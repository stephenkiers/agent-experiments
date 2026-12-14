"""The current time, and the one way times are written: ISO 8601 UTC, e.g. 2027-05-01T08:00:00Z.

Because every stored time has that same fixed shape, times can be compared as strings in SQL.
"""
import time
from datetime import datetime, timezone
from pathlib import Path


def to_text(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(text):
    """Read an ISO 8601 time that states its time zone. Raises ValueError otherwise."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    moment = datetime.fromisoformat(text.strip())
    if moment.tzinfo is None:
        raise ValueError("time zone missing")
    try:
        return moment.astimezone(timezone.utc).replace(microsecond=0)
    except OverflowError as error:
        raise ValueError("time out of range") from error


class Clock:
    """Real time, unless DATA_DIR/now.txt exists (used by tests to move the clock)."""

    def __init__(self, data_dir):
        self._file = Path(data_dir) / "now.txt"
        self._last = None

    def now(self):
        for _ in range(50):
            try:
                self._last = parse(self._file.read_text(encoding="utf-8"))
                return self._last
            except FileNotFoundError:
                return datetime.now(timezone.utc).replace(microsecond=0)
            except ValueError:
                time.sleep(0.01)  # probably caught half-way through being rewritten
        if self._last is None:
            raise ValueError(f"{self._file} does not contain an ISO 8601 UTC time")
        return self._last

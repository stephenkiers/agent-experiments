"""The current time, and conversion between text and seconds since 1970 (UTC)."""
import time
from datetime import datetime, timezone
from pathlib import Path


def parse(text):
    """Seconds since 1970 for an ISO 8601 time that states its offset (e.g. Z)."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("time has no offset")
    return int(moment.timestamp())


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise (used by tests)."""

    def __init__(self, data_dir):
        self._override = Path(data_dir) / "now.txt"
        self._last_read = None

    def now(self):
        for _ in range(20):
            try:
                self._last_read = parse(self._override.read_text(encoding="utf-8"))
                return self._last_read
            except FileNotFoundError:
                return int(time.time())
            except (ValueError, OverflowError):
                time.sleep(0.01)  # probably caught half-way through a rewrite
        if self._last_read is None:
            raise ValueError(f"{self._override} does not contain a time")
        return self._last_read

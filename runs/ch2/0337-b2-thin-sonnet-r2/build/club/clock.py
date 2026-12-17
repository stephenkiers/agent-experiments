"""The current time, which DATA_DIR/now.txt can override."""
import time
from datetime import datetime, timezone


def parse(text):
    """Read an ISO 8601 time that states its zone; return it in UTC."""
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        raise ValueError("time has no zone")
    return value.astimezone(timezone.utc)


def iso(value):
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir):
        self.path = data_dir / "now.txt"
        self._last = None

    def now(self):
        # The file may be caught half-written, so try again before giving up.
        for _ in range(20):
            try:
                self._last = parse(self.path.read_text("utf-8").strip())
                return self._last
            except FileNotFoundError:
                return datetime.now(timezone.utc)
            except ValueError:
                time.sleep(0.005)
        if self._last is None:
            raise RuntimeError(f"{self.path} does not hold a UTC time")
        return self._last

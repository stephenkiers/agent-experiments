"""The current time (which tests can override with DATA_DIR/now.txt) and time formats."""

import sys
from datetime import datetime, timezone


def parse(text):
    """Read an ISO 8601 time. A time without an offset is taken to be UTC."""
    value = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).replace(microsecond=0)


def iso(value):
    """The one format used for storage and replies, so stored times sort as text."""
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir):
        self.path = data_dir / "now.txt"
        self._last_read = None

    def now(self):
        try:
            self._last_read = parse(self.path.read_text())
        except FileNotFoundError:
            return datetime.now(timezone.utc).replace(microsecond=0)
        except (OSError, ValueError) as error:
            # Probably caught half way through being rewritten. Falling back to
            # the real time could fire reminders early, so reuse the last value.
            if self._last_read is None:
                raise RuntimeError(f"cannot read {self.path}: {error}") from error
            print(f"warning: cannot read {self.path}: {error}", file=sys.stderr)
        return self._last_read

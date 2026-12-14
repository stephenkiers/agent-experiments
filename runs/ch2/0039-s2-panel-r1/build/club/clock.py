"""The current time. DATA_DIR/now.txt overrides the real clock when it exists."""
import os
import sys
from datetime import datetime, timezone


def iso(moment):
    """UTC time as stored and returned: 2027-05-01T08:00:00Z. Sorts as text."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(text):
    """Read an ISO 8601 time that states its offset. Raises ValueError otherwise."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("time has no time zone")
    return moment.astimezone(timezone.utc).replace(microsecond=0)


class Clock:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last_good = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                self._last_good = parse(handle.read())
            return self._last_good
        except FileNotFoundError:
            self._last_good = None
        except (OSError, ValueError, OverflowError) as error:
            # Most likely caught half-way through being rewritten.
            if self._last_good:
                return self._last_good
            print(f"warning: cannot read {self.path}: {error}", file=sys.stderr)
        return datetime.now(timezone.utc).replace(microsecond=0)

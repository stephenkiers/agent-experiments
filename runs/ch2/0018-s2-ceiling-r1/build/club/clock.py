"""The current time, and the two ways times are written.

Times are stored and compared as aware UTC datetimes (ISO 8601 with a "Z" in the
data file). Anything a person sees is converted to the club's own time zone.
"""

import os
import time
from datetime import datetime, timezone

UTC = timezone.utc


def parse(text, assume=UTC):
    """Read an ISO 8601 time. A time without an offset is taken to be in `assume`."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=assume)
    return moment.astimezone(UTC)


def stamp(moment):
    """The stored form of a time."""
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise (used by the tests)."""

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        for _ in range(5):
            try:
                with open(self._path, encoding="utf-8") as handle:
                    self._last_read = parse(handle.read())
                return self._last_read
            except FileNotFoundError:
                return datetime.now(UTC)
            except (OSError, ValueError):
                time.sleep(0.01)  # probably caught halfway through being rewritten
        return self._last_read or datetime.now(UTC)

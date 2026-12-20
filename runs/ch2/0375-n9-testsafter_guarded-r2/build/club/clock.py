"""The current time (which DATA_DIR/now.txt can override) and time formats."""

import time
from datetime import datetime, timezone

STORED = "%Y-%m-%dT%H:%M:%SZ"


def parse(text):
    """ISO 8601 text to an aware UTC datetime. Raises ValueError."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    if not 1900 <= moment.year <= 9000:
        raise ValueError("year out of range")
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def stamp(moment):
    """The stored form. It sorts in time order as plain text."""
    return moment.strftime(STORED)


def for_people(moment, zone):
    local = moment.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


class Clock:
    def __init__(self, data_dir):
        self.path = data_dir / "now.txt"
        self._last = None

    def now(self):
        # The file may be caught half-rewritten, so try a few times and then
        # keep the last good value rather than jump to the real time.
        for _ in range(5):
            try:
                self._last = parse(self.path.read_text(encoding="utf-8"))
                return self._last
            except FileNotFoundError:
                return datetime.now(timezone.utc).replace(microsecond=0)
            except ValueError:
                time.sleep(0.02)
        if self._last is None:
            raise ValueError(f"{self.path} does not contain a time")
        return self._last

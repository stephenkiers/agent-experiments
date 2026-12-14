"""The current time, and conversion to and from text.

All times are stored and compared in UTC. The club's time zone matters only for what people read
and for working out when "09:00, two days before" is.
"""

import time
from datetime import datetime, timezone


def parse_time(text, assume=timezone.utc):
    """Parse ISO 8601. A time with no offset is taken to be in the zone `assume`."""
    value = datetime.fromisoformat(text.strip())
    if value.tzinfo is None:
        value = value.replace(tzinfo=assume)
    return value.astimezone(timezone.utc)


def format_utc(value):
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class Clock:
    def __init__(self, data_dir):
        self._override = data_dir / "now.txt"

    def now(self):
        """The time in now.txt if that file exists (read afresh each call), else the real time."""
        for attempt in range(5):
            try:
                return parse_time(self._override.read_text(encoding="utf-8"))
            except FileNotFoundError:
                return datetime.now(timezone.utc)
            except ValueError:
                # Probably caught mid-rewrite. Never fall back to the real time here.
                if attempt == 4:
                    raise
                time.sleep(0.02)

"""The current time. `DATA_DIR/now.txt`, when present, overrides the real clock."""
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")


class Clock:
    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_good = None

    def now(self):
        """An aware UTC datetime, read afresh each time."""
        try:
            with open(self._path, encoding="utf-8") as f:
                text = f.read().strip()
            value = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except FileNotFoundError:
            return datetime.now(timezone.utc)
        except (OSError, ValueError):
            # Most likely caught half-way through being rewritten.
            return self._last_good or datetime.now(timezone.utc)
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        self._last_good = value.astimezone(timezone.utc)
        return self._last_good


def stamp(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def uk_date(moment):
    return moment.astimezone(UK).date()

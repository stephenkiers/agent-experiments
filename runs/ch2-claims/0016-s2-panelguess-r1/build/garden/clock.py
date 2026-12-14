"""The current time, and the UK calendar.

Times are kept as UTC text such as 2027-01-10T12:00:00Z, which sorts correctly.
"""

import re
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")
_ISO_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:?\d\d)?")


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise (used by tests)."""

    def __init__(self, data_dir):
        self._override = data_dir / "now.txt"

    def now(self):
        # Retry, in case the file is read while it is being rewritten. Falling
        # back to the real time would set off timed work at the wrong moment.
        for _ in range(10):
            try:
                text = self._override.read_text().strip()
            except FileNotFoundError:
                return datetime.now(timezone.utc).replace(microsecond=0)
            if _ISO_TIME.fullmatch(text):
                moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
                if moment.tzinfo is None:
                    moment = moment.replace(tzinfo=timezone.utc)
                return moment.astimezone(timezone.utc)
            time.sleep(0.02)
        raise RuntimeError(f"{self._override} does not contain an ISO 8601 time")


def stamp(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_stamp(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def uk_date(moment):
    return moment.astimezone(UK).date()

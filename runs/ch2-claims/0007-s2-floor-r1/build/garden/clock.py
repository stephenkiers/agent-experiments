"""The current time. DATA_DIR/now.txt, when present, overrides the system clock."""

import time
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    LOCAL_ZONE = ZoneInfo("Europe/London")
except ZoneInfoNotFoundError:
    LOCAL_ZONE = timezone.utc


class Clock:
    def __init__(self, data_dir: Path):
        self.override = data_dir / "now.txt"

    def now(self) -> datetime:
        for attempt in range(5):
            try:
                text = self.override.read_text().strip()
                # Python before 3.11 does not read a trailing "Z".
                moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
            except FileNotFoundError:
                return datetime.now(timezone.utc)
            except ValueError:
                # The file may be half way through being rewritten.
                if attempt == 4:
                    raise
                time.sleep(0.02)
            else:
                if moment.tzinfo is None:
                    moment = moment.replace(tzinfo=timezone.utc)
                return moment.astimezone(timezone.utc)

    def today(self) -> date:
        """Today's date where the garden is, which in summer is not always the UTC date."""
        return self.now().astimezone(LOCAL_ZONE).date()


def stamp(moment: datetime) -> str:
    """Format a UTC time. Stamps of this form sort in time order."""
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")

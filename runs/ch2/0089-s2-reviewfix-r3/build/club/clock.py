"""The current time (which the tests control through now.txt) and time formatting."""
import os
import time
from datetime import datetime, timezone, tzinfo

from .errors import ClockError
from .limits import CLOCK_READ_ATTEMPTS, CLOCK_RETRY_SECONDS

ISO = "%Y-%m-%dT%H:%M:%SZ"
EARLIEST_YEAR, LATEST_YEAR = 2000, 2200


def to_iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime(ISO)


def parse_iso(text: str) -> datetime:
    """Parse an ISO 8601 time that states its zone. Raises ValueError otherwise."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None or not EARLIEST_YEAR <= moment.year <= LATEST_YEAR:
        raise ValueError("not a usable time")
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def local_short(moment: datetime, zone: tzinfo) -> str:
    return moment.astimezone(zone).strftime("%Y-%m-%d %H:%M")


def local_long(moment: datetime, zone: tzinfo) -> str:
    local = moment.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


class Clock:
    def __init__(self, data_dir: str) -> None:
        self.path = os.path.join(data_dir, "now.txt")

    def now(self) -> datetime:
        """The time in now.txt if it exists, else the real time.

        Raises ClockError if the file stays unreadable. There is deliberately no fallback:
        a wrong time could send reminders on the wrong day.
        """
        problem = ""
        for _ in range(CLOCK_READ_ATTEMPTS):  # the file may be caught half-written
            try:
                with open(self.path, encoding="utf-8") as handle:
                    return parse_iso(handle.read())
            except FileNotFoundError:
                return datetime.now(timezone.utc).replace(microsecond=0)
            except (ValueError, OSError) as error:
                problem = str(error)
                time.sleep(CLOCK_RETRY_SECONDS)
        raise ClockError(f"{self.path} does not give an ISO 8601 UTC time: {problem}")

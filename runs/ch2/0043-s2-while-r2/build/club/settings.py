"""The committee's settings (DATA_DIR/config.json), the clock, and club-time conversions."""

import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Config:
    timezone: str = "Europe/London"
    late_window_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9

    def __post_init__(self):
        ZoneInfo(self.timezone)  # raises if unknown
        limits = {"late_window_hours": 24 * 365, "reminder_days": 365, "reminder_hour": 23}
        for name, maximum in limits.items():
            value = getattr(self, name)
            if type(value) is not int or not 0 <= value <= maximum:
                raise ValueError(f"{name} must be a whole number from 0 to {maximum}")

    @property
    def zone(self):
        return ZoneInfo(self.timezone)

    def local(self, timestamp):
        return datetime.fromtimestamp(timestamp, self.zone)

    def spoken(self, timestamp):
        """A time as written in emails, e.g. 'Saturday 1 May 2027 at 09:00 (BST)'."""
        when = self.local(timestamp)
        return f"{when:%A} {when.day} {when:%B %Y} at {when:%H:%M} ({when.tzname()})"

    def reminder_due(self, starts_at):
        day = self.local(starts_at).date() - timedelta(days=self.reminder_days)
        return datetime.combine(day, time(self.reminder_hour), self.zone).timestamp()

    def in_late_window(self, starts_at, now):
        return now >= starts_at - self.late_window_hours * 3600


class ConfigFile:
    """Read afresh each time, so edits apply without a restart.

    A broken edit is logged and the last good settings stay in force.
    """

    def __init__(self, path: Path):
        self.path = path
        self.last_good = Config()
        self.last_error = None
        if not path.exists():
            path.write_text(json.dumps(asdict(Config()), indent=2) + "\n", encoding="utf-8")

    def read(self):
        try:
            self.last_good = Config(**json.loads(self.path.read_text(encoding="utf-8")))
            self.last_error = None
        except FileNotFoundError:
            self.last_good = Config()
        except (OSError, ValueError, TypeError, KeyError) as error:
            if str(error) != self.last_error:
                self.last_error = str(error)
                log.error("Ignoring %s: %s", self.path, error)
        return self.last_good


def parse_time(text, zone=timezone.utc):
    """ISO 8601 to a Unix timestamp. A time with no offset is taken to be in `zone`."""
    when = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if when.tzinfo is None:
        when = when.replace(tzinfo=zone)
    return int(when.timestamp())


class Clock:
    """The real time, unless DATA_DIR/now.txt says otherwise."""

    def __init__(self, path: Path):
        self.path = path
        self.last_read = None

    def now(self):
        try:
            self.last_read = parse_time(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            self.last_read = None
        except (OSError, ValueError):
            pass  # caught half-written: keep the previous reading
        if self.last_read is None:
            return int(datetime.now(timezone.utc).timestamp())
        return self.last_read

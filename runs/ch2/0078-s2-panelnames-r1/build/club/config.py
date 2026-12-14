"""The committee's numbers, in DATA_DIR/config.json. Read afresh, so edits need no restart."""

import json
import logging
import os
from dataclasses import asdict, dataclass
from zoneinfo import ZoneInfo

from .errors import StartupError
from .validate import is_email

log = logging.getLogger("club")

# name -> (lowest, highest) allowed whole number
NUMBERS = {
    "late_window_hours": (0, 24 * 365),
    "claim_hours": (1, 24 * 365),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
}


@dataclass(frozen=True)
class Settings:
    late_window_hours: int = 24
    claim_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    timezone: str = "Europe/London"
    club_contact: str = ""

    @property
    def zone(self):
        return ZoneInfo(self.timezone)


def parse(text):
    """Settings from the text of config.json. Raises ValueError saying what is wrong."""
    values = json.loads(text)
    if not isinstance(values, dict):
        raise ValueError("it must be a JSON object, in { }")
    unknown = sorted(set(values) - set(asdict(Settings())))
    if unknown:
        raise ValueError(f"unknown setting: {', '.join(unknown)}")
    for name, (low, high) in NUMBERS.items():
        value = values.get(name, low)
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"{name} must be a whole number from {low} to {high}")
    settings = Settings(**values)
    try:
        settings.zone
    except Exception:
        raise ValueError(f"timezone {settings.timezone!r} is not a known time zone name") from None
    contact = settings.club_contact
    if not isinstance(contact, str) or (contact and not is_email(contact)):
        raise ValueError('club_contact must be one email address, or ""')
    return settings


class SettingsFile:
    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "config.json")
        self._last_good = Settings()
        self._reported = None

    def load_at_startup(self):
        if not os.path.exists(self._path):
            with open(self._path, "w", encoding="utf-8") as handle:
                json.dump(asdict(Settings()), handle, indent=2)
                handle.write("\n")
        try:
            self._last_good = self._read()
        except (OSError, ValueError) as problem:
            raise StartupError(f"there is a mistake in {self._path}: {problem}") from None

    def current(self):
        """The latest good settings. A bad edit is logged and the previous values stay in use."""
        try:
            self._last_good = self._read()
            self._reported = None
        except FileNotFoundError:
            self._last_good = Settings()
        except (OSError, ValueError) as problem:
            if str(problem) != self._reported:
                self._reported = str(problem)
                log.error("Mistake in %s, still using the previous settings: %s", self._path, problem)
        return self._last_good

    def _read(self):
        with open(self._path, encoding="utf-8") as handle:
            return parse(handle.read())

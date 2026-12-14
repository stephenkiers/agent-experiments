"""The clock and the committee's settings. Both are re-read whenever needed."""

import json
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

log = logging.getLogger("club")


@dataclass(frozen=True)
class Config:
    late_window_hours: float = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    timezone: ZoneInfo = ZoneInfo("Europe/London")


_CHECKS = {
    "late_window_hours": lambda v: type(v) in (int, float) and 0 <= v <= 24 * 366,
    "reminder_days": lambda v: type(v) is int and 0 <= v <= 366,
    "reminder_hour": lambda v: type(v) is int and 0 <= v <= 23,
    "timezone": lambda v: isinstance(v, str),
}


def parse_time(text):
    """Read an ISO 8601 time that states its offset, and return it in UTC."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    value = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("time has no time zone")
    return value.astimezone(timezone.utc).replace(microsecond=0)


def format_time(value):
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Settings:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self._last_now = None
        self._last_warning = None

    def now(self):
        """The time in DATA_DIR/now.txt if there is one, else the real time."""
        path = self.data_dir / "now.txt"
        for _ in range(5):
            try:
                self._last_now = parse_time(path.read_text())
                return self._last_now
            except FileNotFoundError:
                return datetime.now(timezone.utc)
            except ValueError:
                time.sleep(0.02)  # probably caught it half written
        if self._last_now is None:
            raise RuntimeError(f"{path} does not hold a UTC time")
        return self._last_now

    def config(self):
        """DATA_DIR/config.json. A missing or bad setting takes its default."""
        values, problems = {}, []
        try:
            raw = json.loads((self.data_dir / "config.json").read_text())
            if not isinstance(raw, dict):
                raise ValueError("it must be a JSON object")
        except FileNotFoundError:
            raw = {}
        except (OSError, ValueError) as error:
            raw = {}
            problems.append(f"cannot read it ({error})")

        for name, value in raw.items():
            if name not in _CHECKS or not _CHECKS[name](value):
                problems.append(f"ignoring {name!r}: {value!r}")
            elif name == "timezone":
                try:
                    values[name] = ZoneInfo(value)
                except (KeyError, ValueError, OSError):
                    problems.append(f"unknown timezone {value!r}")
            else:
                values[name] = value

        warning = "; ".join(problems)
        if warning and warning != self._last_warning:
            log.warning("config.json: %s", warning)
        self._last_warning = warning
        return Config(**values)

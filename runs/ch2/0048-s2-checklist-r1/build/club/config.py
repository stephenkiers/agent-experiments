"""Club settings, read once at start from DATA_DIR/config.json."""
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Config:
    late_window_hours: float = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    timezone: ZoneInfo = ZoneInfo("Europe/London")


def _whole(value, low, high):
    return type(value) is int and low <= value <= high


_CHECKS = {
    "late_window_hours": (lambda v: type(v) in (int, float) and 0 <= v <= 24 * 365,
                          "a number of hours, 0 or more"),
    "reminder_days": (lambda v: _whole(v, 0, 365), "a whole number of days, 0 to 365"),
    "reminder_hour": (lambda v: _whole(v, 0, 23), "a whole hour, 0 to 23"),
    "timezone": (lambda v: isinstance(v, str), 'an IANA name such as "Europe/London"'),
}


def load(data_dir: Path) -> Config:
    """Every key is optional. A wrong value stops the server with a plain message."""
    path = data_dir / "config.json"
    if not path.exists():
        return Config()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("it must be a JSON object")
        settings = {}
        for key, value in raw.items():
            if key not in _CHECKS:
                print(f"config.json: ignoring unknown setting {key!r}", file=sys.stderr)
                continue
            valid, expected = _CHECKS[key]
            if not valid(value):
                raise ValueError(f"{key} must be {expected}")
            settings[key] = ZoneInfo(value) if key == "timezone" else value
    except (OSError, ValueError, KeyError) as error:  # KeyError: unknown time zone
        sys.exit(f"Cannot use {path}: {error}")
    return Config(**settings)

"""Settings: the environment, plus optional overrides in DATA_DIR/config.json."""

import json
import os
from dataclasses import dataclass, fields
from pathlib import Path
from zoneinfo import ZoneInfo

# Settings that may appear in config.json, with the smallest value allowed.
NUMBER_SETTINGS = {
    "late_window_hours": (0, 24 * 365),
    "reminder_days": (1, 365),
    "reminder_hour": (0, 23),
    "empty_place_alert_hours": (0, 24 * 365),
}


@dataclass(frozen=True)
class Config:
    data_dir: Path
    port: int
    organiser_email: str
    timezone: ZoneInfo = ZoneInfo("Europe/London")
    late_window_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    empty_place_alert_hours: int = 6


def load(environ=os.environ):
    missing = [n for n in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not environ.get(n)]
    if missing:
        raise SystemExit("Set these environment variables: " + ", ".join(missing))
    data_dir = Path(environ["DATA_DIR"])
    data_dir.mkdir(parents=True, exist_ok=True)

    settings = {}
    path = data_dir / "config.json"
    if path.exists():
        settings = json.loads(path.read_text(encoding="utf-8"))
        unknown = set(settings) - {f.name for f in fields(Config)}
        unknown |= set(settings) & {"data_dir", "port", "organiser_email"}
        if unknown:
            raise SystemExit(f"Unknown settings in {path}: {', '.join(sorted(unknown))}")
        for name, (low, high) in NUMBER_SETTINGS.items():
            value = settings.get(name, low)
            if type(value) is not int or not low <= value <= high:
                raise SystemExit(f"{name} in {path} must be a whole number from {low} to {high}")
        if "timezone" in settings:
            settings["timezone"] = ZoneInfo(settings["timezone"])

    return Config(
        data_dir=data_dir,
        port=int(environ["PORT"]),
        organiser_email=environ["ORGANISER_EMAIL"],
        **settings,
    )

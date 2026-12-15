"""The per-request context: the time now, the settings in use, and the club's timezone."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Ctx:
    now: datetime  # the current time, UTC
    settings: dict  # from config.json, as checked by config.check_config
    tz: ZoneInfo  # the club's timezone
    templates_dir: Path

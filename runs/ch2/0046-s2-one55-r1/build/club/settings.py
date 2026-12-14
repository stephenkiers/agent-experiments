"""Configuration, the clock, and how times are read and written."""

import json
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

UTC = timezone.utc


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    organiser_email: str
    timezone: ZoneInfo
    reminder_days: int
    reminder_hour: int
    late_window_hours: int
    club_name: str
    club_contact: str

    def local(self, moment):
        """A moment as the club reads it, e.g. 'Saturday 1 May 2027 at 09:00'."""
        t = moment.astimezone(self.timezone)
        return f"{t:%A} {t.day} {t:%B %Y} at {t:%H:%M}"


def load(environ=os.environ):
    """Read the environment and the optional DATA_DIR/config.json.

    Raises SystemExit with a readable message if something is unusable, so a
    typo is noticed at start-up rather than when a reminder is due.
    """
    data_dir = Path(environ.get("DATA_DIR") or "data")
    data_dir.mkdir(parents=True, exist_ok=True)
    organiser = (environ.get("ORGANISER_EMAIL") or "").strip().lower()
    if not organiser:
        raise SystemExit("Set ORGANISER_EMAIL to the first organiser's address.")

    path = data_dir / "config.json"
    try:
        config = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (OSError, ValueError) as error:
        raise SystemExit(f"Cannot read {path}: {error}")
    if not isinstance(config, dict):
        raise SystemExit(f"{path} must contain a JSON object.")

    def number(key, default, highest):
        value = config.get(key, default)
        if type(value) is not int or not 0 <= value <= highest:
            raise SystemExit(f"{key} in {path} must be a whole number from 0 to {highest}.")
        return value

    def text(key, default):
        value = config.get(key, default)
        if not isinstance(value, str) or not value.strip():
            raise SystemExit(f"{key} in {path} must be a non-empty string.")
        return value.strip()

    zone_name = text("timezone", "Europe/London")
    try:
        zone = ZoneInfo(zone_name)
    except Exception:
        raise SystemExit(f"Unknown timezone {zone_name!r} in {path}.")

    return Settings(
        data_dir=data_dir,
        organiser_email=organiser,
        timezone=zone,
        reminder_days=number("reminder_days", 2, 365),
        reminder_hour=number("reminder_hour", 9, 23),
        late_window_hours=number("late_window_hours", 24, 24 * 365),
        club_name=text("club_name", "Walking Club"),
        club_contact=text("club_contact", organiser),
    )


def parse_time(text, assume=UTC):
    """Parse ISO 8601. A time without an offset is taken to be in `assume`."""
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=assume)
    return moment.astimezone(UTC)


def format_time(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def now(settings):
    """The current time, or the time in DATA_DIR/now.txt if that file exists."""
    path = settings.data_dir / "now.txt"
    for attempt in range(5):
        try:
            return parse_time(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return datetime.now(UTC)
        except ValueError:
            # Probably caught the file half-written; never guess the real time.
            if attempt == 4:
                raise
            time.sleep(0.02)

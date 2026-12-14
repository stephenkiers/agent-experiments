"""The current time, and conversions. Times are stored as whole seconds since 1970 (UTC)."""
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path


def parse(text: str) -> int:
    """Read an ISO 8601 time that states its zone (`Z` or an offset)."""
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("the time has no zone")
    return int(moment.timestamp())


def now(data_dir: Path) -> int:
    """DATA_DIR/now.txt wins if present, and is read afresh every time."""
    path = data_dir / "now.txt"
    for attempt in range(5):
        try:
            return parse(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return int(time.time())
        except ValueError:
            # Probably caught half-way through being rewritten. Never fall back to
            # the real time: that could send reminders at the wrong moment.
            if attempt == 4:
                raise
            time.sleep(0.02)


def utc_text(seconds: int) -> str:
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_text(seconds: int, zone) -> str:
    return datetime.fromtimestamp(seconds, zone).isoformat()


def spoken(seconds: int, zone) -> str:
    """A time as a member would read it in an email, in club time."""
    moment = datetime.fromtimestamp(seconds, zone)
    return f"{moment:%A} {moment.day} {moment:%B %Y} at {moment:%H:%M}"


def reminder_time(starts_at: int, config) -> int:
    """`reminder_hour` club time, `reminder_days` calendar days before the trip."""
    day = datetime.fromtimestamp(starts_at, config.timezone).date()
    day -= timedelta(days=config.reminder_days)
    moment = datetime(day.year, day.month, day.day, config.reminder_hour,
                      tzinfo=config.timezone)
    # With reminder_days = 0 an early trip could start before the reminder hour.
    return min(int(moment.timestamp()), starts_at - 3600)

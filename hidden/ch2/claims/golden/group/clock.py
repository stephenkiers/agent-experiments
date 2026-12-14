"""The time. `DATA_DIR/now.txt` wins when it exists, and is read afresh every time."""

from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
    GROUP_ZONE = ZoneInfo("Europe/London")
except Exception:  # no zone data on this machine: fall back to UTC
    GROUP_ZONE = timezone.utc


class Clock:
    def __init__(self, data_dir: Path):
        self._file = data_dir / "now.txt"

    def now(self) -> datetime:
        try:
            return parse(self._file.read_text().strip())
        except (OSError, ValueError):
            return datetime.now(timezone.utc)

    def local(self) -> datetime:
        return self.now().astimezone(GROUP_ZONE)

    def today(self) -> date:
        return self.local().date()


def parse(text: str) -> datetime:
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def stamp(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

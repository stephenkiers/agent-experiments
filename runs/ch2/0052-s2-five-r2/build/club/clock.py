"""The current time, which DATA_DIR/now.txt can override."""
from datetime import datetime, timezone
from pathlib import Path


def parse(text: str) -> datetime:
    """Parse an ISO 8601 time that states its offset, and return it in UTC."""
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("time has no offset")
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def fmt(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir: Path):
        self._file = data_dir / "now.txt"
        self._last = None

    def now(self) -> datetime:
        try:
            self._last = parse(self._file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return datetime.now(timezone.utc)
        except ValueError:
            # Probably caught half-way through being rewritten.
            if self._last is None:
                return datetime.now(timezone.utc)
        return self._last

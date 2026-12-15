"""The club's notion of 'now', and reading/writing ISO 8601 UTC times."""

from datetime import datetime, timezone
from pathlib import Path

UTC = timezone.utc


def parse_time(value):
    """Parse an ISO 8601 string into an aware UTC datetime. Raises ValueError."""
    if not isinstance(value, str) or len(value.strip()) <= 10:
        raise ValueError("not a date and time")
    text = value.strip()
    if text[-1] in "zZ":
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC).replace(microsecond=0)


def format_time(moment):
    return moment.astimezone(UTC).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Real time, unless DATA_DIR/now.txt exists; that file is re-read on every call."""

    def __init__(self, data_dir):
        self._path = Path(data_dir) / "now.txt"
        self._last_good = None

    def now(self):
        try:
            text = self._path.read_text().strip()
        except OSError:
            return datetime.now(UTC).replace(microsecond=0)
        try:
            self._last_good = parse_time(text)
        except ValueError:
            # Half-written file: keep the last time we understood.
            if self._last_good is None:
                return datetime.now(UTC).replace(microsecond=0)
        return self._last_good

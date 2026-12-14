"""Time handling. All stored and exchanged times are UTC."""

from datetime import datetime, timezone

FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def parse_time(text):
    """Parse an ISO 8601 time that states its offset. Raises ValueError otherwise."""
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("time has no time zone")
    if not 2000 <= moment.year <= 2999:
        raise ValueError("year out of range")
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def format_time(moment):
    return moment.astimezone(timezone.utc).strftime(FORMAT)


class Clock:
    """The current time, or the time in DATA_DIR/now.txt when that file exists."""

    def __init__(self, data_dir):
        self._file = data_dir / "now.txt"
        self._last_read = None

    def now(self):
        try:
            text = self._file.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            return datetime.now(timezone.utc).replace(microsecond=0)
        try:
            self._last_read = parse_time(text)
        except ValueError:
            # Probably caught half-way through being rewritten.
            if self._last_read is None:
                raise
        return self._last_read

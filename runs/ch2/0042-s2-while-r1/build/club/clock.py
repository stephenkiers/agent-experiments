"""The current time. DATA_DIR/now.txt, if present, overrides the system clock."""
from datetime import datetime, timezone

FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def parse(text):
    """Parse an ISO 8601 time; a time without an offset is taken as UTC."""
    moment = datetime.fromisoformat(text.strip())
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def format(moment):
    """The one stored form of a time. Strings in this form sort in time order."""
    return moment.astimezone(timezone.utc).strftime(FORMAT)


class Clock:
    def __init__(self, data_dir):
        self._file = data_dir / "now.txt"
        self._last_read = None

    def now(self):
        try:
            text = self._file.read_text()
        except FileNotFoundError:
            return datetime.now(timezone.utc).replace(microsecond=0)
        try:
            self._last_read = parse(text)
        except ValueError:
            # Probably caught half-written. Never fall back to the real time here,
            # which could send reminders that are not due.
            if self._last_read is None:
                raise
        return self._last_read

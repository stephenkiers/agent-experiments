"""The current time, which DATA_DIR/now.txt can override."""
from datetime import datetime, timezone

FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def parse(text):
    """An ISO 8601 time with a zone, as an aware UTC datetime (whole seconds)."""
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("time has no zone")
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def stamp(moment):
    """The stored form. Stamps sort in time order."""
    return moment.astimezone(timezone.utc).strftime(FORMAT)


class Clock:
    def __init__(self, data_dir):
        self.path = data_dir / "now.txt"
        self._last_read = None

    def now(self):
        try:
            text = self.path.read_text()
        except FileNotFoundError:
            self._last_read = None
            return datetime.now(timezone.utc).replace(microsecond=0)
        try:
            self._last_read = parse(text)
        except ValueError:
            # Probably caught mid-rewrite. Falling back to the real time could
            # send reminders early, so keep the last good value.
            if self._last_read is None:
                raise
        return self._last_read

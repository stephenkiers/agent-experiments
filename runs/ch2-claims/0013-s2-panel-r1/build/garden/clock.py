"""The current time. DATA_DIR/now.txt, when present, overrides the real clock."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")


class Clock:
    def __init__(self, data_dir):
        self.path = data_dir / "now.txt"
        self._last_read = None

    def now(self):
        try:
            text = self.path.read_text().strip()
        except FileNotFoundError:
            self._last_read = None
            return datetime.now(timezone.utc)
        try:
            self._last_read = parse_time(text)
        except ValueError:
            # Probably caught the file half written: keep the last good time
            # rather than jumping to the real one.
            if self._last_read is None:
                raise
        return self._last_read

    def today(self):
        """The date in the UK, which is what members mean by 'today'."""
        return self.now().astimezone(UK).date()


def parse_time(text):
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def stamp(moment):
    """Fixed-width UTC text, so stored times also compare correctly as strings."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

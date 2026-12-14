"""The current time, which DATA_DIR/now.txt can override (used by tests)."""
from datetime import datetime, timezone
from pathlib import Path


class Clock:
    def __init__(self, data_dir):
        self.path = Path(data_dir) / "now.txt"
        self.last_read = None

    def now(self):
        try:
            written = self.path.read_text().strip()
        except FileNotFoundError:
            return datetime.now(timezone.utc)
        try:
            if "T" not in written:
                raise ValueError(written)
            moment = datetime.fromisoformat(written.replace("Z", "+00:00"))
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
        except ValueError:
            # Probably caught half-way through being rewritten.
            return self.last_read or datetime.now(timezone.utc)
        self.last_read = moment
        return moment

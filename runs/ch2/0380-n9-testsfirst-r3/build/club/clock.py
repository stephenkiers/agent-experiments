"""The current time (from DATA_DIR/now.txt when present) and the one time format we use."""
import os
from datetime import datetime, timezone


def parse(text):
    """Read an ISO 8601 time; one without a zone is taken as UTC."""
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def stamp(moment):
    """Fixed-width UTC text, so stored times also sort and compare correctly as strings."""
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self.last = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                self.last = parse(f.read())
        except FileNotFoundError:
            return datetime.now(timezone.utc).replace(microsecond=0)
        except ValueError:
            # Caught half-way through being rewritten: keep the previous reading.
            if self.last is None:
                raise
        return self.last

"""The current time, and the one text format used for times everywhere.

Stored times are UTC strings like 2027-05-01T08:00:00Z, so comparing the
strings compares the times.
"""
import datetime as dt
import os

UTC = dt.timezone.utc


def format_time(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(text):
    """Read an ISO 8601 time. A time without a zone is taken as UTC."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = dt.datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise (used for testing)."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self.last_read = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                self.last_read = parse_time(handle.read())
        except FileNotFoundError:
            self.last_read = None
        except (OSError, ValueError):
            pass  # Caught half-written: keep the last good value.
        return self.last_read or dt.datetime.now(UTC).replace(microsecond=0)

"""The current time, and how times are read, stored and shown.

Times are stored as UTC text ("2027-05-01T08:00:00Z"), which sorts correctly.
"""
import os
from datetime import datetime, timezone

UTC = timezone.utc


def parse(text, default_zone=UTC):
    """Read an ISO 8601 time. A time without an offset is in `default_zone`."""
    moment = datetime.fromisoformat(text.strip())
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=default_zone)
    return moment.astimezone(UTC).replace(microsecond=0)


def stamp(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def spoken(moment, zone):
    """For emails, in club time: "Saturday 1 May 2027 at 09:00 (BST)"."""
    local = moment.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M} ({local.tzname()})"


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise (used by tests)."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self.last_read = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as file:
                text = file.read()
        except FileNotFoundError:
            return datetime.now(UTC).replace(microsecond=0)
        try:
            self.last_read = parse(text)
        except ValueError:
            # Probably caught half-way through being rewritten.
            if self.last_read is None:
                raise
        return self.last_read

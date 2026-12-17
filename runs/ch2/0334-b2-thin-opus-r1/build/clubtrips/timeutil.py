"""Time handling: parsing, formatting and the (test-controllable) clock."""

import os
from datetime import datetime, timezone

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def parse_time(value):
    """Parse an ISO 8601 string into an aware UTC datetime.

    A time without an offset is taken to be UTC. Raises ValueError on anything else.
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError("not a time")
    text = value.strip()
    if text[-1] in "Zz":
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def format_time(moment):
    """Format a datetime as ISO 8601 UTC, e.g. 2027-05-01T08:00:00Z."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def describe_local(moment, tz):
    """Human wording for emails, in club time: 'Saturday 1 May 2027 at 09:00'."""
    local = moment.astimezone(tz)
    return (f"{DAY_NAMES[local.weekday()]} {local.day} {MONTH_NAMES[local.month - 1]} "
            f"{local.year} at {local:%H:%M}")


class Clock:
    """The current time. `DATA_DIR/now.txt`, when present, overrides the real clock.

    The file is read afresh on every call so the clock can be moved while running.
    """

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                text = handle.read().strip()
        except OSError:
            return datetime.now(timezone.utc)
        try:
            return parse_time(text)
        except ValueError:
            # A half-written or empty file: fall back rather than fail the request.
            return datetime.now(timezone.utc)

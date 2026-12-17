"""The current time, and helpers for the ISO 8601 times used everywhere.

If `DATA_DIR/now.txt` exists, the time in it is "now". It is read afresh on
every call so tests (or a volunteer checking something) can move the clock.
"""

import os
import sys
from datetime import datetime, timezone


def parse_time(text):
    """Parse an ISO 8601 time. Times without a zone are taken as UTC."""
    if not isinstance(text, str):
        raise ValueError("not a string")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).replace(microsecond=0)


def format_time(value):
    """Format a time the way the API and the database store it."""
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last_file_time = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                text = f.read()
        except FileNotFoundError:
            return datetime.now(timezone.utc).replace(microsecond=0)
        try:
            self._last_file_time = parse_time(text)
        except ValueError:
            # Most likely caught half-way through being rewritten. Keep the
            # last good value rather than jumping to the real time.
            if self._last_file_time is None:
                print(f"warning: cannot read a time from {self.path}", file=sys.stderr)
                return datetime.now(timezone.utc).replace(microsecond=0)
        return self._last_file_time

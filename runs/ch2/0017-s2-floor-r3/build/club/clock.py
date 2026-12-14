"""The current time, and the one text format we use for times.

Inside the service a time is a whole number of seconds since the Unix epoch.
"""

import time
from datetime import datetime, timezone
from pathlib import Path


def parse(text):
    """ISO 8601 with a time zone ('Z' or an offset) to epoch seconds."""
    if not isinstance(text, str):
        raise ValueError("a time must be a string")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("a time needs a time zone, for example 2027-05-01T08:00:00Z")
    try:
        return int(moment.timestamp())
    except OverflowError as error:
        raise ValueError("time out of range") from error


def to_iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_words(seconds):
    moment = datetime.fromtimestamp(seconds, timezone.utc)
    return f"{moment:%A} {moment.day} {moment:%B %Y} at {moment:%H:%M} UTC"


class Clock:
    """Real time, unless the override file (DATA_DIR/now.txt) exists."""

    def __init__(self, override_file):
        self._file = Path(override_file)

    def now(self):
        attempts_left = 5
        while True:
            try:
                return parse(self._file.read_text())
            except FileNotFoundError:
                return int(time.time())
            except ValueError:
                # Most likely caught halfway through being rewritten.
                attempts_left -= 1
                if not attempts_left:
                    raise
                time.sleep(0.01)

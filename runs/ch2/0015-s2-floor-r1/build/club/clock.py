"""The current time, which DATA_DIR/now.txt can override (used by tests).

Inside the service a time is a number of seconds since 1970 (UTC).
"""

import logging
import time
from datetime import datetime, timezone
from pathlib import Path


def parse_time(text, require_zone=True):
    """Turn an ISO 8601 string into seconds since 1970. Raises ValueError."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        if require_zone:
            raise ValueError("time has no time zone")
        moment = moment.replace(tzinfo=timezone.utc)
    try:
        return int(moment.astimezone(timezone.utc).timestamp())
    except OverflowError as error:
        raise ValueError("time out of range") from error


def _utc(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc)


def to_iso(seconds):
    return _utc(seconds).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_words(seconds):
    """For emails, e.g. 'Saturday 1 May 2027 at 08:00 UTC'."""
    moment = _utc(seconds)
    return f"{moment:%A} {moment.day} {moment:%B %Y} at {moment:%H:%M} UTC"


class Clock:
    def __init__(self, data_dir):
        self._file = Path(data_dir) / "now.txt"
        self._last_read = None

    def now(self):
        try:
            self._last_read = parse_time(self._file.read_text(), require_zone=False)
        except FileNotFoundError:
            return int(time.time())
        except (OSError, ValueError):
            # Most likely caught half-way through being rewritten.
            logging.warning("could not read %s", self._file)
            if self._last_read is None:
                return int(time.time())
        return self._last_read

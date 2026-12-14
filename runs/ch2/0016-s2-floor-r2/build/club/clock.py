"""The current time, and conversion between ISO 8601 text and epoch seconds.

Times are stored everywhere as whole seconds since the epoch (UTC).
"""
import os
import time
from datetime import datetime, timezone


def parse_time(text, assume_utc=False):
    """Return epoch seconds for an ISO 8601 string, or raise ValueError."""
    if not isinstance(text, str):
        raise ValueError("a time must be a string")
    text = text.strip()
    if text[-1:] in ("Z", "z"):
        text = text[:-1] + "+00:00"  # fromisoformat only accepts Z from 3.11
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        if not assume_utc:
            raise ValueError("a time needs a timezone, for example a final Z")
        moment = moment.replace(tzinfo=timezone.utc)
    try:
        return int(moment.astimezone(timezone.utc).timestamp())
    except OverflowError:
        raise ValueError("time out of range") from None


def _utc(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc)


def format_iso(seconds):
    return _utc(seconds).strftime("%Y-%m-%dT%H:%M:%SZ")


def format_for_people(seconds):
    moment = _utc(seconds)
    return f"{moment:%A} {moment.day} {moment:%B %Y at %H:%M} UTC"


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise (used by the tests)."""

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                value = parse_time(handle.read(), assume_utc=True)
        except FileNotFoundError:
            return int(time.time())
        except ValueError:
            # Probably caught half way through being rewritten. Falling back to
            # the real time could send reminders early, so reuse the last value.
            if self._last_read is None:
                raise
            return self._last_read
        self._last_read = value
        return value

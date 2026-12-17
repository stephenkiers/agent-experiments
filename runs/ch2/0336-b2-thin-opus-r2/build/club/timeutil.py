"""Time parsing, formatting and the club clock."""

import os
from datetime import datetime, timezone


def parse_time(value):
    """Parse an ISO 8601 timestamp into an aware UTC datetime.

    Raises ValueError for anything that is not a usable timestamp. A time
    without an offset is taken to be UTC.
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError("not a timestamp")
    text = value.strip()
    if text[-1] in "zZ":
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def format_time(moment):
    """Format an aware datetime as ISO 8601 UTC, e.g. 2027-05-01T08:00:00Z."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def format_local(moment, tz):
    """Human-readable local time for emails, e.g. 'Saturday 1 May 2027, 08:00'."""
    local = moment.astimezone(tz)
    return f"{local:%A} {local.day} {local:%B %Y}, {local:%H:%M}"


class Clock:
    """The current time: real UTC time, unless DATA_DIR/now.txt overrides it.

    The file is read afresh on every call so tests can move the clock. If the
    file is caught half-written, the last good value is used.
    """

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_override = None

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                text = handle.read().strip()
        except FileNotFoundError:
            return datetime.now(timezone.utc)
        except OSError:
            text = ""
        if text:
            try:
                self._last_override = parse_time(text)
            except ValueError:
                pass
        return self._last_override or datetime.now(timezone.utc)

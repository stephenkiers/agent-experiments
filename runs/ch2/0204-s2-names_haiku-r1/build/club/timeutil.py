"""Time helpers.

Times are stored and compared in UTC. Text read by people (emails, trip times
on the screens) is written in the club's own timezone, by `fmt_club`.
"""

import logging
from datetime import datetime, timezone
from pathlib import Path

UTC = timezone.utc
log = logging.getLogger("club")


def utc_now():
    return datetime.now(UTC)


def parse_utc(text):
    """Parse an ISO 8601 time that includes a timezone, such as 2027-05-01T08:00:00Z.

    Returns the time in UTC. Raises ValueError if the text is not such a time.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("expected a time as text")
    value = text.strip()
    if value[-1] in "Zz":
        value = value[:-1] + "+00:00"
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("the time has no timezone")
    return parsed.astimezone(UTC)


def fmt_utc(moment):
    """Format a time the way the API sends it, e.g. 2027-05-01T08:00:00Z."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def fmt_club(moment, tz):
    """Format a time for people to read, in the club's timezone.

    Example: 'Saturday 1 May 2027 at 08:00'.
    """
    local = moment.astimezone(tz)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


class Clock:
    """The current time.

    If the file at `path` (DATA_DIR/now.txt) exists, the time written in it is
    the current time, and it is read afresh on every call. Otherwise the real
    clock is used.
    """

    def __init__(self, path):
        self.path = Path(path)

    def now(self):
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return utc_now()
        except OSError as exc:
            log.error("Could not read %s (%s); using the real clock.", self.path, exc)
            return utc_now()
        try:
            return parse_utc(text)
        except ValueError:
            log.error("%s does not hold an ISO 8601 UTC time; using the real clock.", self.path)
            return utc_now()

"""The service's clock and time formatting.

If ``DATA_DIR/now.txt`` exists, the UTC time written in it is "now"; the file
is read afresh on every call so the tests can move the clock while the server
runs. Otherwise the real time is used.

All times are handled as aware UTC datetimes inside the service and sent out as
``2027-05-01T08:00:00Z``. Times shown to people (in emails) use the club's
timezone and a 24-hour clock.
"""

import logging
import os
from datetime import datetime, timezone

log = logging.getLogger(__name__)


def parse_utc(text):
    """Parse ISO 8601 text that carries a zone (``Z`` or an offset) into UTC.

    Raises ValueError for anything else, including times without a zone,
    because a time without a zone is ambiguous.
    """
    if not isinstance(text, str):
        raise ValueError("time must be text")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        raise ValueError("time must include a zone, e.g. Z")
    return parsed.astimezone(timezone.utc)


def to_iso(moment):
    """Format a datetime as ``YYYY-MM-DDTHH:MM:SSZ`` (UTC, whole seconds)."""
    if moment is None:
        return None
    return moment.astimezone(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_good = None
        self._last_bad = None

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as f:
                text = f.read()
        except FileNotFoundError:
            return datetime.now(timezone.utc)
        except OSError as exc:
            log.warning("could not read %s: %s", self._path, exc)
            return self._fallback()
        try:
            moment = parse_utc(text)
        except ValueError:
            # The file may be caught half-rewritten; keep the last good time
            # rather than jumping to the real time. Log each bad text once.
            if text != self._last_bad:
                self._last_bad = text
                if text.strip():
                    log.warning("ignoring unreadable time in %s: %r", self._path, text)
            return self._fallback()
        self._last_good = moment
        return moment

    def _fallback(self):
        return self._last_good or datetime.now(timezone.utc)


class ClubTime:
    """Formats times in the club's timezone, 24-hour clock (client answer Q29)."""

    def __init__(self, zone):
        self.zone = zone

    def local(self, moment):
        return moment.astimezone(self.zone)

    def hhmm(self, moment):
        return self.local(moment).strftime("%H:%M")

    def date_and_time(self, moment):
        """For example ``Saturday 1 May 2027 at 09:00``."""
        local = self.local(moment)
        return f"{local.strftime('%A')} {local.day} {local.strftime('%B %Y')} at {local.strftime('%H:%M')}"

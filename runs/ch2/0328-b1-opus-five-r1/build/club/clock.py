"""The service's idea of "now", and time formatting.

If ``DATA_DIR/now.txt`` exists, the ISO 8601 UTC time written in it is the
current time.  The file is read afresh on every call to ``Clock.now()`` so the
time can be moved while the server runs.  Otherwise the real time is used.

Times are stored and returned in the API as UTC strings like
``2027-05-01T08:00:00Z``.  Anything shown to people (emails) uses the club's
time zone and 24-hour HH:MM, via ``Clock.show()``.
"""

import logging
import os
from datetime import datetime, timezone

log = logging.getLogger(__name__)

_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_MONTHS = ("January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December")


def parse_utc(text):
    """Parse an ISO 8601 time that carries a zone (``Z`` or ``+00:00`` etc.).

    Returns an aware datetime in UTC.  Raises ValueError for anything else,
    including times with no zone, which would be ambiguous.
    """
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("time has no zone")
    return moment.astimezone(timezone.utc)


def format_utc(moment):
    """The API form of a time: ``2027-05-01T08:00:00Z`` (whole seconds)."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    def __init__(self, data_dir, club_zone):
        self._path = os.path.join(data_dir, "now.txt")
        self.zone = club_zone
        self._last_bad_text = None

    def now(self):
        """The current time as an aware UTC datetime."""
        try:
            with open(self._path, encoding="utf-8") as handle:
                text = handle.read().strip()
        except FileNotFoundError:
            text = ""
        except OSError as error:
            log.warning("Could not read %s (%s); using the real time.", self._path, error)
            text = ""
        if text:
            try:
                return parse_utc(text)
            except ValueError:
                if text != self._last_bad_text:  # say it once, not on every tick
                    self._last_bad_text = text
                    log.warning("%s holds %r, which is not an ISO 8601 UTC time; "
                                "using the real time.", self._path, text)
        return datetime.now(timezone.utc).replace(microsecond=0)

    def now_text(self):
        return format_utc(self.now())

    def local(self, moment):
        """A time converted to the club's time zone."""
        return moment.astimezone(self.zone)

    def show(self, moment):
        """A time for people to read, in club time: ``Saturday 1 May 2027, 09:00``."""
        local = self.local(moment)
        return (f"{_DAYS[local.weekday()]} {local.day} {_MONTHS[local.month - 1]} "
                f"{local.year}, {local:%H:%M}")

    def show_time(self, moment):
        """Just the club-time clock time, 24-hour: ``09:00``."""
        return f"{self.local(moment):%H:%M}"

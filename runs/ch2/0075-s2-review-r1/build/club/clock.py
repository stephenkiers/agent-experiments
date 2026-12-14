"""The current time, and how times are read and written.

All times are timezone-aware UTC datetimes in code, and "YYYY-MM-DDTHH:MM:SSZ"
strings in the database and in replies. Strings in that form sort in time order,
so SQL can compare them directly.
"""

import logging
from datetime import datetime, timezone

log = logging.getLogger(__name__)


def parse(text):
    """Parse an ISO 8601 time that states its timezone. Raises ValueError."""
    if not isinstance(text, str):
        raise ValueError("time must be a string")
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("time must state a timezone")
    try:
        return moment.astimezone(timezone.utc).replace(microsecond=0)
    except OverflowError as error:
        raise ValueError("time out of range") from error


def stamp(moment):
    return moment.isoformat(timespec="seconds").replace("+00:00", "Z")


class Clock:
    """Real time, unless DATA_DIR/now.txt exists (used by the tests)."""

    def __init__(self, override_file):
        self.override_file = override_file
        self._last_override = None

    def now(self):
        try:
            text = self.override_file.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            return datetime.now(timezone.utc).replace(microsecond=0)
        try:
            self._last_override = parse(text)
        except ValueError:
            # Most likely caught halfway through being rewritten. Falling back
            # to the real time could send reminders or end sessions wrongly.
            if self._last_override is None:
                raise
            log.warning("ignoring unreadable time %r in %s", text, self.override_file)
        return self._last_override

"""The current time, and how times are written. Stored times are UTC ISO 8601 strings."""
import logging
import os
from datetime import datetime, timedelta, timezone

ISO = "%Y-%m-%dT%H:%M:%SZ"


def to_iso(moment):
    return moment.astimezone(timezone.utc).strftime(ISO)


def from_iso(text):
    """Parse ISO 8601. A time without a zone is taken to be UTC. Raises ValueError."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise. Read afresh on every call."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                self._last = from_iso(handle.read())
        except FileNotFoundError:
            self._last = None
            return datetime.now(timezone.utc).replace(microsecond=0)
        except (OSError, ValueError) as error:
            # The file may be half written. Never jump to real time because of that.
            logging.warning("could not read %s: %s", self.path, error)
            if self._last is None:
                return datetime.now(timezone.utc).replace(microsecond=0)
        return self._last


def local_text(moment, zone):
    """For example 'Saturday 15 May 10:00', in the club's time zone."""
    local = moment.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %H:%M}"


def reminder_due(starts_at, zone, days, hour):
    day = starts_at.astimezone(zone).date() - timedelta(days=days)
    return datetime(day.year, day.month, day.day, hour, tzinfo=zone).astimezone(timezone.utc)

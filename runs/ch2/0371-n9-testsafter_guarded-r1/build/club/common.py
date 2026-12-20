"""Small things every other module needs: refusals, the clock and time formats."""
import logging
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger("club")


class Refused(Exception):
    """A request that is turned down. The message is shown to members as it is."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def parse_time(text):
    """Read an ISO 8601 time. A time without a zone is taken to be UTC."""
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def format_time(moment):
    """The one way times are stored and returned. These strings sort in time order."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_text(moment, zone):
    """A time as members read it, for example 'Saturday 1 May 2027 at 09:00'."""
    local = moment.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


class Clock:
    """The real time, unless DATA_DIR/now.txt says otherwise."""

    def __init__(self, data_dir):
        self.path = Path(data_dir) / "now.txt"
        self._last = None

    def now(self):
        try:
            self._last = parse_time(self.path.read_text())
        except FileNotFoundError:
            self._last = None
        except (OSError, ValueError, OverflowError):
            # Probably caught half-written: keep the last good value.
            if self._last is None:
                log.warning("now.txt could not be read; using the real time")
        return self._last or datetime.now(timezone.utc).replace(microsecond=0)

"""The club's idea of 'now'. DATA_DIR/now.txt, if present, overrides the real time."""
import logging
import os
from datetime import datetime, timezone

from .errors import bad_request

log = logging.getLogger("club")
UTC = timezone.utc


def parse_time(text):
    """Parse an ISO 8601 time into an aware UTC datetime. Raises ValueError."""
    if not isinstance(text, str):
        raise ValueError("not a string")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


def format_time(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time_field(value, field):
    try:
        return parse_time(value)
    except ValueError:
        raise bad_request(f"{field} must be an ISO 8601 time such as 2027-05-01T08:00:00Z.")


class Clock:
    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last = None  # last good value of now.txt, kept if the file is caught mid-rewrite

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as f:
                self._last = parse_time(f.read())
        except FileNotFoundError:
            self._last = None
        except (OSError, ValueError) as exc:
            log.warning("now.txt unreadable (%s); keeping the previous value", exc)
        return self._last or datetime.now(UTC)

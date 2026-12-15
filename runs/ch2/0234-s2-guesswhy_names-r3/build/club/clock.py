"""Current time and time formatting.

All stored times are UTC ISO 8601 strings ending in Z. Anything shown to people
is converted to the club's own time zone.
"""
import datetime as dt
import os
import re

UTC = dt.timezone.utc
_ISO = re.compile(r"^(\d{4}-\d\d-\d\d)T(\d\d:\d\d:\d\d)(\.\d+)?Z$")
_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
           "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def parse_utc(text):
    """Parse '2027-05-01T08:00:00Z'. Returns None if it is not in that form."""
    if not isinstance(text, str):
        return None
    match = _ISO.match(text.strip())
    if not match:
        return None
    date, time, fraction = match.groups()
    try:
        return dt.datetime.fromisoformat(f"{date}T{time}{fraction or ''}+00:00")
    except ValueError:
        return None


def format_utc(moment):
    return moment.astimezone(UTC).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_text(moment, tz):
    """Club-local, 24-hour: 'Sat 02 May 2027, 14:30'."""
    local = moment.astimezone(tz)
    return (f"{_DAYS[local.weekday()]} {local.day:02d} {_MONTHS[local.month - 1]} "
            f"{local.year}, {local.hour:02d}:{local.minute:02d}")


def reminder_due(starts_at, tz, days, hour):
    """The moment (UTC) the reminder for a trip starting at `starts_at` is due:
    `days` calendar days earlier, at `hour`:00 on the club's local clock."""
    day = starts_at.astimezone(tz).date() - dt.timedelta(days=days)
    local = dt.datetime(day.year, day.month, day.day, hour, 0, tzinfo=tz)
    return local.astimezone(UTC)


class Clock:
    """Real time, unless DATA_DIR/now.txt exists; it is re-read on every call."""

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                moment = parse_utc(handle.read().strip())
        except OSError:
            moment = None
        return moment or dt.datetime.now(UTC)

"""The current time, and how times are read and written."""
import datetime as dt
import os
import time

UTC = dt.timezone.utc
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")


def parse_iso(text):
    """ISO 8601 with a zone, to seconds since the epoch.  Raises ValueError."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = dt.datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("no time zone")
    try:
        return moment.timestamp()
    except OverflowError as exc:
        raise ValueError("time out of range") from exc


def iso(seconds):
    return dt.datetime.fromtimestamp(seconds, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_text(seconds, zone):
    """For people: 'Saturday 12 June 2027, 10:00' in the club's time zone."""
    m = dt.datetime.fromtimestamp(seconds, zone)
    return (f"{DAYS[m.weekday()]} {m.day} {MONTHS[m.month - 1]} {m.year}, "
            f"{m.hour:02d}:{m.minute:02d}")


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last_good = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                text = handle.read()
        except FileNotFoundError:
            self._last_good = None
            return time.time()
        try:
            self._last_good = parse_iso(text)
        except ValueError:
            # The file may be half written. Never jump to real time because of that.
            if self._last_good is None:
                raise
        return self._last_good

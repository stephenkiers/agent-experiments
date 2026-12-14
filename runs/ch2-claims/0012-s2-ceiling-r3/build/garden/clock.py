"""The current time, and UK calendar rules.

Instants are kept in UTC. "Days", "today" and "18:00" mean UK time.
"""

from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise.

    The file is read every time, so it can be rewritten while we run.
    """

    def __init__(self, override_file):
        self._file = override_file
        self._last_read = None

    def now(self):
        try:
            text = self._file.read_text().strip()
        except FileNotFoundError:
            return datetime.now(timezone.utc).replace(microsecond=0)
        try:
            self._last_read = parse_time(text)
        except ValueError:
            # Probably caught half-way through being rewritten.
            if self._last_read is None:
                return datetime.now(timezone.utc).replace(microsecond=0)
        return self._last_read

    def today(self):
        return uk_date(self.now())


def parse_time(text):
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def format_time(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def uk_date(moment):
    return moment.astimezone(UK).date()


def uk_time_on(day, hour):
    """The instant at which UK clocks read `hour`:00 on `day`."""
    return datetime.combine(day, time(hour), tzinfo=UK).astimezone(timezone.utc)


def financial_year_start(day):
    """The group's year runs 1 April to 31 March."""
    return date(day.year if day.month >= 4 else day.year - 1, 4, 1)

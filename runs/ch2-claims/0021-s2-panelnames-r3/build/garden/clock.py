"""The current time. `DATA_DIR/now.txt`, when present, overrides the real clock.

Times are kept and compared in UTC. Calendar dates ("today", the digest hour,
financial years) follow the UK calendar.
"""

import time
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")


class Clock:
    def __init__(self, override_file):
        self.override_file = override_file

    def now(self):
        # Retry briefly in case the file is read while it is being rewritten.
        # Never fall back to the real time: that could fire timed work early.
        for attempt in range(10):
            try:
                text = self.override_file.read_text().strip()
            except FileNotFoundError:
                return datetime.now(timezone.utc)
            try:
                return parse_time(text)
            except ValueError:
                if attempt == 9:
                    raise
                time.sleep(0.01)

    def today(self):
        return uk_date(self.now())


def parse_time(text):
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def format_time(moment):
    """Fixed width, so stored times also sort correctly as text."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def uk_date(moment):
    return moment.astimezone(UK).date()


def financial_year(start_year):
    """First and last day of the group's year that begins on 1 April of `start_year`."""
    return date(start_year, 4, 1), date(start_year + 1, 3, 31)


def financial_year_of(day):
    return financial_year(day.year if day.month >= 4 else day.year - 1)

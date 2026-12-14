"""The current time, and UK calendar rules.

All times are stored in UTC. Anything a person would call "a day" (spend dates,
the 18:00 digest, the financial year) is worked out in UK time.
"""
import os
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")
UTC = timezone.utc


def format_time(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(text):
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise (used by the tests)."""

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")
        self._last_good = None

    def now(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                self._last_good = parse_time(handle.read())
        except FileNotFoundError:
            return datetime.now(UTC)
        except (OSError, ValueError):
            # Caught half-way through being rewritten: keep the previous time.
            if self._last_good is None:
                return datetime.now(UTC)
        return self._last_good


def uk_date(moment):
    return moment.astimezone(UK).date()


def latest_uk_time(moment, at):
    """The most recent occurrence, at or before `moment`, of UK clock time `at`."""
    day = uk_date(moment)
    candidate = datetime.combine(day, at, tzinfo=UK)
    if candidate > moment:
        candidate = datetime.combine(day - timedelta(days=1), at, tzinfo=UK)
    return candidate.astimezone(UTC)


DIGEST_TIME = time(18, 0)


def financial_year_start(day):
    """The group's year runs 1 April to 31 March."""
    return date(day.year if day.month >= 4 else day.year - 1, 4, 1)

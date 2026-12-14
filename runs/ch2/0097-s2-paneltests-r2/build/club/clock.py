"""The current time, and how times are read, stored and written for people.

Times are handled as aware UTC datetimes and stored as `2027-05-01T08:00:00Z`.
"""
import os
from datetime import datetime, timedelta, timezone

DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December")


def parse(text):
    """Read an ISO 8601 time; one without a zone is taken as UTC. Raises ValueError."""
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def stamp(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def friendly(moment, zone):
    """For example `Sat 12 June 09:00`, in the club's time zone."""
    local = moment.astimezone(zone)
    return (f"{DAYS[local.weekday()]} {local.day} {MONTHS[local.month - 1]} "
            f"{local:%H:%M}")


def reminder_time(starts_at, zone, days_before, hour):
    day = starts_at.astimezone(zone).date() - timedelta(days=days_before)
    return datetime(day.year, day.month, day.day, hour, tzinfo=zone).astimezone(timezone.utc)


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise (read afresh every time)."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self.last = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                self.last = parse(f.read())
        except FileNotFoundError:
            self.last = None
        except (OSError, ValueError):
            pass  # caught half-written: keep the last good value
        return self.last or datetime.now(timezone.utc).replace(microsecond=0)

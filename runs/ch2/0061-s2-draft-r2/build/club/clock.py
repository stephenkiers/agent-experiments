"""The current time, and how times are read and written.

All times are stored as UTC text ("2027-05-01T08:00:00Z"), which sorts correctly.
"""
import os
import time
from datetime import datetime, timezone

FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def parse(text):
    """Read an ISO 8601 time that states its offset. Raises ValueError."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("time has no time zone")
    try:
        return moment.astimezone(timezone.utc).replace(microsecond=0)
    except OverflowError:
        raise ValueError("time out of range") from None


def show(moment):
    return moment.astimezone(timezone.utc).strftime(FORMAT)


def now(data_dir):
    """The time in DATA_DIR/now.txt if that file exists, else the real time."""
    path = os.path.join(data_dir, "now.txt")
    for attempt in range(5):
        try:
            with open(path, encoding="utf-8") as file:
                return parse(file.read())
        except FileNotFoundError:
            return datetime.now(timezone.utc).replace(microsecond=0)
        except ValueError:
            # The file may be half written. Never guess the time: that could
            # send reminders early.
            if attempt == 4:
                raise
            time.sleep(0.02)

"""The current time (which DATA_DIR/now.txt can override) and time formats.

Times are stored and compared as "YYYY-MM-DDTHH:MM:SSZ" strings, which sort
in time order.
"""
import datetime as dt
import os
import time

UTC = dt.timezone.utc


def parse(text):
    """An ISO 8601 time as an aware UTC datetime. Raises ValueError."""
    value = dt.datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def stamp(value):
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def now(data_dir):
    path = os.path.join(data_dir, "now.txt")
    for attempt in range(5):
        try:
            with open(path, encoding="utf-8") as f:
                return parse(f.read()).replace(microsecond=0)
        except FileNotFoundError:
            break
        except ValueError:
            if attempt == 4:
                raise
            time.sleep(0.02)   # it may be half way through being rewritten
    return dt.datetime.now(UTC).replace(microsecond=0)


def in_words(value, zone):
    """For emails: "Saturday 1 May 2027 at 09:00", in the club's time zone."""
    local = value.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"

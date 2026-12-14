"""The current time, and how times are written and shown."""
import datetime as dt
import os

UTC = dt.timezone.utc


def parse(text):
    """Read an ISO 8601 time with a timezone ('Z' or an offset) into UTC."""
    if not isinstance(text, str):
        raise ValueError("a time must be text, like 2027-05-01T08:00:00Z")
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    value = dt.datetime.fromisoformat(text)
    if value.tzinfo is None:
        raise ValueError("a time needs a timezone, like 2027-05-01T08:00:00Z")
    return value.astimezone(UTC).replace(microsecond=0)


def iso(value):
    """The stored and transmitted form. Sorts correctly as text."""
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise (used by tests)."""

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")
        self._last_read = None

    def now(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                self._last_read = parse(handle.read())
        except FileNotFoundError:
            self._last_read = None
        except (OSError, ValueError):
            pass  # caught half way through a rewrite: keep the last good value
        return self._last_read or dt.datetime.now(UTC).replace(microsecond=0)


def show(value, timezone):
    """A time as people read it: club time, 24-hour clock."""
    local = value.astimezone(timezone)
    return f"{local:%a} {local.day} {local:%B %Y} at {local:%H:%M}"

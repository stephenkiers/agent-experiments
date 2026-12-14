"""The current time, and the one format we use to store and send times.

Times are stored as "YYYY-MM-DDTHH:MM:SSZ" (UTC), so they sort as text.
"""

from datetime import datetime, timezone


def parse(text):
    """Read an ISO 8601 time. A time without an offset is taken to be UTC."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def stamp(moment):
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Clock:
    """Real time, unless DATA_DIR/now.txt says otherwise."""

    def __init__(self, data_dir):
        self._override = data_dir / "now.txt"
        self._last_read = None

    def now(self):
        try:
            self._last_read = parse(self._override.read_text("utf-8"))
        except FileNotFoundError:
            self._last_read = None
        except ValueError:
            pass  # caught half-way through being rewritten: keep the last good value
        return self._last_read or datetime.now(timezone.utc).replace(microsecond=0)

"""The current time. DATA_DIR/now.txt, when present, overrides the real clock."""

import time
from datetime import datetime, timezone


def parse(text):
    """Read an ISO 8601 time that states its offset. Raises ValueError."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("time has no time zone")
    return moment.astimezone(timezone.utc)


def stamp(moment):
    """The one format used in the database and in replies. Sorts by time."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def now(data_dir):
    path = data_dir / "now.txt"
    for attempt in range(5):
        try:
            return parse(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return datetime.now(timezone.utc)
        except ValueError:
            if attempt == 4:
                raise
            time.sleep(0.02)  # someone is part-way through rewriting it

"""The current time, and the one time format used in storage and in the API."""

import time
from datetime import datetime, timezone
from pathlib import Path


def parse(text):
    """Read an ISO 8601 time. A time without an offset is taken as UTC."""
    if not isinstance(text, str):
        raise ValueError("not a time")
    text = text.strip()
    if text[-1:] in ("Z", "z"):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def format(moment):
    """Fixed-width UTC, so that stored times also sort correctly as text."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def now(data_dir):
    """DATA_DIR/now.txt if it exists (used by tests), otherwise the real time."""
    path = Path(data_dir) / "now.txt"
    for _ in range(20):
        try:
            return parse(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return datetime.now(timezone.utc).replace(microsecond=0)
        except ValueError:
            time.sleep(0.01)  # probably caught halfway through being rewritten
    # Never fall back to the real time here: it could send reminders wrongly.
    raise RuntimeError(f"cannot read a time from {path}")

"""The current time, which DATA_DIR/now.txt can override (used by tests)."""

import time
from datetime import datetime, timezone
from pathlib import Path

FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def now(data_dir):
    override = Path(data_dir) / "now.txt"
    for attempt in range(5):
        try:
            text = override.read_text().strip()
        except FileNotFoundError:
            return datetime.now(timezone.utc).replace(microsecond=0)
        try:
            return parse(text)
        except ValueError:
            # Probably caught the file half way through being rewritten.
            if attempt == 4:
                raise
            time.sleep(0.02)


def parse(text):
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def stamp(moment):
    """Format a time for storage and replies. These strings sort in time order."""
    return moment.strftime(FORMAT)

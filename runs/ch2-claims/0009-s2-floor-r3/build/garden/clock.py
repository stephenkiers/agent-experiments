"""The current time, which DATA_DIR/now.txt can override (used by tests)."""

import os
import time
from datetime import datetime, timezone

FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def to_text(moment):
    # These strings sort in time order, so the database can compare them directly.
    return moment.strftime(FORMAT)


class Clock:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "now.txt")

    def now(self):
        for attempt in range(5):
            try:
                with open(self.path, encoding="utf-8") as file:
                    text = file.read().strip()
            except FileNotFoundError:
                return datetime.now(timezone.utc).replace(microsecond=0)
            try:
                return datetime.strptime(text, FORMAT).replace(tzinfo=timezone.utc)
            except ValueError:
                if attempt == 4:
                    raise
                time.sleep(0.02)  # the file may be half-way through being rewritten

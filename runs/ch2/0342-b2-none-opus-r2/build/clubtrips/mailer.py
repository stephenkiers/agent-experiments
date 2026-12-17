"""Outgoing mail.

There is no mail server: each email is written as one JSON file in
DATA_DIR/outbox/ with `to`, `subject`, `body` and `kind`. Something else (a
cron job with a real mailer, say) can pick them up from there.

Files are named so that sorting by name gives the order they were sent in,
and each one is written elsewhere first and moved into place, so a reader
never sees a half-written file.
"""

import json
import os
import threading
import time
import uuid
from pathlib import Path


class Outbox:
    def __init__(self, data_dir):
        self.dir = Path(data_dir) / "outbox"
        self._staging = Path(data_dir) / "outbox-staging"
        self.dir.mkdir(parents=True, exist_ok=True)
        self._staging.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._last = 0

    def write(self, message):
        with self._lock:
            # Strictly increasing, even if two emails go out in the same nanosecond.
            stamp = max(time.time_ns(), self._last + 1)
            self._last = stamp
        name = f"{stamp}-{message['kind']}-{uuid.uuid4().hex[:8]}.json"
        staged = self._staging / name
        with open(staged, "w", encoding="utf-8") as f:
            json.dump(message, f, indent=1)
        os.replace(staged, self.dir / name)

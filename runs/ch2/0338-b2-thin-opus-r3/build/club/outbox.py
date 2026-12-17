"""Outgoing mail. There is no mail server: each email is one JSON file in
`DATA_DIR/outbox/` with `to`, `subject`, `body` and `kind`.

Files are written to `DATA_DIR/tmp/` first and then moved into place, so a
reader never sees a half-written email.
"""

import json
import os
import threading
import time
import uuid


class Outbox:
    def __init__(self, data_dir):
        self.dir = os.path.join(data_dir, "outbox")
        self.tmp_dir = os.path.join(data_dir, "tmp")
        os.makedirs(self.dir, exist_ok=True)
        os.makedirs(self.tmp_dir, exist_ok=True)
        self._lock = threading.Lock()
        self._count = 0

    def send(self, to, subject, body, kind):
        with self._lock:
            self._count += 1
            name = f"{time.time_ns()}-{self._count:06d}-{kind}-{uuid.uuid4().hex[:8]}.json"
        message = {"to": to, "subject": subject, "body": body, "kind": kind}
        tmp_path = os.path.join(self.tmp_dir, name)
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(message, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, os.path.join(self.dir, name))

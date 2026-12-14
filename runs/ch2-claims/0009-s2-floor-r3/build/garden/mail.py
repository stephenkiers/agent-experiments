"""There is no mail server: each email is written as a JSON file in DATA_DIR/outbox/."""

import json
import os
import time
import uuid


class Outbox:
    def __init__(self, data_dir):
        self.folder = os.path.join(data_dir, "outbox")
        self.staging = os.path.join(data_dir, "outbox-tmp")
        os.makedirs(self.folder, exist_ok=True)
        os.makedirs(self.staging, exist_ok=True)

    def send(self, to, subject, body, kind):
        name = f"{time.time_ns()}-{uuid.uuid4().hex}.json"
        staged = os.path.join(self.staging, name)
        with open(staged, "w", encoding="utf-8") as file:
            json.dump({"to": to, "subject": subject, "body": body, "kind": kind}, file)
        # Moving it into place means a reader never sees a half-written email.
        os.replace(staged, os.path.join(self.folder, name))

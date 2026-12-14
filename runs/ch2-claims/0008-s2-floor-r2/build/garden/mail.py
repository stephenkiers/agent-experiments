"""Outgoing email. There is no mail server: each message is a file in DATA_DIR/outbox."""

import json
import os
import time
import uuid
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    body: str
    kind: str


def send(data_dir, email):
    outbox = data_dir / "outbox"
    outbox.mkdir(exist_ok=True)
    name = f"{time.time_ns()}-{uuid.uuid4().hex}"
    # Write then rename, so a reader never sees a half-written message.
    partial = outbox / f"{name}.tmp"
    partial.write_text(json.dumps(asdict(email), indent=2), encoding="utf-8")
    os.replace(partial, outbox / f"{name}.json")

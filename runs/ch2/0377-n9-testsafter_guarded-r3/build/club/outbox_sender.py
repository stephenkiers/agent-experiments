"""The default mail sender: one JSON file per email in DATA_DIR/outbox/.

A replacement (named in MAIL_SENDER) only has to provide `send(message)`, raising
an exception if the message could not be sent.
"""
import json
import os
import time
import uuid
from pathlib import Path


def send(message):
    outbox = Path(os.environ["DATA_DIR"]) / "outbox"
    outbox.mkdir(parents=True, exist_ok=True)
    name = f"{time.time_ns()}-{uuid.uuid4().hex[:8]}"
    partial = outbox / f".{name}.partial"
    partial.write_text(json.dumps(message, ensure_ascii=False, indent=2), encoding="utf-8")
    partial.replace(outbox / f"{name}.json")  # readers never see half a file

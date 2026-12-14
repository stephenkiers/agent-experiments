"""The default mail sender: each message becomes one JSON file in DATA_DIR/outbox/.

A replacement (see MAIL_SENDER) is any module with send(message). It must raise an exception if
the message was not accepted, and should set its own network timeouts. `message` has `id`, `to`,
`subject`, `body`, `kind` and sometimes `reply_to` (a list). A message may be offered again with
the same `id` if the server stops mid-send.
"""
import json
import os
from pathlib import Path


def send(message):
    data_dir = Path(os.environ["DATA_DIR"])
    outbox = data_dir / "outbox"
    outbox.mkdir(parents=True, exist_ok=True)
    # Written elsewhere and moved into place, so a half-written file is never seen in the outbox.
    partial = data_dir / f".{message['id']}.partial"
    partial.write_text(json.dumps(message, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(partial, outbox / f"{message['id']}.json")

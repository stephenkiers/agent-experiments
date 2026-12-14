"""The default mail sender: each message becomes a JSON file in DATA_DIR/outbox/."""

import json
import os
import time
import uuid


def send(message):
    folder = os.path.join(os.environ.get("DATA_DIR", "data"), "outbox")
    os.makedirs(folder, exist_ok=True)
    name = "%020d-%s" % (time.time_ns(), uuid.uuid4().hex[:8])
    partial = os.path.join(folder, name + ".partial")
    with open(partial, "w", encoding="utf-8") as handle:
        json.dump(message, handle, ensure_ascii=False, indent=2)
    # Renamed into place so that a reader never sees half a message.
    os.replace(partial, os.path.join(folder, name + ".json"))

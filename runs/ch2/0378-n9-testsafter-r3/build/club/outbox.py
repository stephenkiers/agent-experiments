"""The default mail sender: writes each message to DATA_DIR/outbox/ as a JSON file.

To use a real mail service, write a module with its own send(message) and name it in MAIL_SENDER.
"""
import json
import os
import time
import uuid


def send(message):
    folder = os.path.join(os.environ.get("DATA_DIR", "data"), "outbox")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{time.time_ns()}-{uuid.uuid4().hex[:8]}.json")
    with open(path + ".tmp", "w", encoding="utf-8") as handle:
        json.dump(message, handle, ensure_ascii=False, indent=2)
    os.replace(path + ".tmp", path)  # readers never see half a file

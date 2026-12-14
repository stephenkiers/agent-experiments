"""Write each email as one JSON file in DATA_DIR/outbox/."""
import json
import os
from pathlib import Path


class OutboxSender:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)

    def send(self, message):
        folder = self.data_dir / "outbox"
        folder.mkdir(exist_ok=True)
        # Named after the message, so sending it again after a crash cannot duplicate it.
        temporary = self.data_dir / f".mail-{message['id']}.tmp"
        temporary.write_text(json.dumps(
            {key: message[key] for key in ("to", "subject", "body", "kind", "reply_to")},
            indent=2), encoding="utf-8")
        os.replace(temporary, folder / f"{message['id']:08d}.json")


def create(data_dir):
    return OutboxSender(data_dir)

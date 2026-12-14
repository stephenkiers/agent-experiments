"""Outgoing email. There is no mail server, so each message is a JSON file in the outbox.

To send real email, replace Outbox.send; nothing else needs to change.
"""

import json
import os
import secrets
import time
from pathlib import Path


class Outbox:
    def __init__(self, data_dir: Path):
        self.folder = data_dir / "outbox"
        self.folder.mkdir(parents=True, exist_ok=True)

    def send(self, to: str, kind: str, subject: str, body: str) -> None:
        message = {"to": to, "kind": kind, "subject": subject, "body": body}
        name = f"{time.time_ns():020d}-{secrets.token_hex(4)}"
        partial = self.folder / f"{name}.tmp"
        partial.write_text(json.dumps(message), encoding="utf-8")
        # Renaming is atomic, so whatever reads the outbox never sees half a message.
        os.replace(partial, self.folder / f"{name}.json")

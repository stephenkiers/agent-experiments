"""Where outgoing email goes.

The sender is chosen by the MAIL_SENDER environment variable:
  - unset (or "outbox"): each message is written as one JSON file in DATA_DIR/outbox/.
  - otherwise: the name of an importable Python module with a send(message)
    function. The message is the same dict the outbox would hold.

A sender that raises an exception has failed to send; the service keeps the
message and retries it (see service.py).
"""

import importlib
import json
import os
import time
import uuid

from .errors import StartupError


class OutboxSender:
    """Writes each message to its own JSON file, atomically."""

    def __init__(self, folder):
        self._folder = folder
        os.makedirs(folder, exist_ok=True)

    def send(self, message):
        address = message.get("to")
        if not isinstance(address, str) or "@" not in address:
            raise ValueError(f"{address!r} is not an email address")
        name = f"{time.time_ns()}-{uuid.uuid4().hex[:8]}-{message['kind']}.json"
        temp = os.path.join(self._folder, "." + name + ".tmp")
        with open(temp, "w", encoding="utf-8") as handle:
            json.dump(message, handle, indent=2, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, os.path.join(self._folder, name))


def load_sender(name, outbox_dir):
    """Return the sender named by MAIL_SENDER, or refuse to start."""
    if not name or name == "outbox":
        return OutboxSender(outbox_dir)
    try:
        module = importlib.import_module(name)
    except ImportError as exc:
        raise StartupError(f"MAIL_SENDER is '{name}', which cannot be imported: {exc}") from exc
    if not callable(getattr(module, "send", None)):
        raise StartupError(f"MAIL_SENDER module '{name}' has no send(message) function")
    return module

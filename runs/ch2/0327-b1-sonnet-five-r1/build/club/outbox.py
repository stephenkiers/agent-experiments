"""The default mail sender: one JSON file per email in DATA_DIR/outbox/."""

import json
import os


class Outbox:
    def __init__(self, data_dir):
        self.directory = os.path.join(data_dir, "outbox")
        os.makedirs(self.directory, exist_ok=True)

    def write(self, message, name):
        """Write atomically. Sending the same mail again replaces the same file."""
        temporary = os.path.join(self.directory, f".{name}.tmp")
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(message, handle, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, os.path.join(self.directory, f"{name}.json"))
        folder = os.open(self.directory, os.O_RDONLY)
        try:
            os.fsync(folder)
        finally:
            os.close(folder)

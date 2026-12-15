"""Saving the state to DATA_DIR/state.json.

Each save writes a new file and renames it over the old one, so a crash leaves
either the old state or the new one, never a mix. A save that changes nothing
writes nothing.
"""

import json
import os


class Store:
    def __init__(self, data_dir):
        self._dir = data_dir
        self.path = os.path.join(data_dir, "state.json")
        self._saved_text = None

    def exists(self):
        return os.path.exists(self.path)

    def load(self):
        """Read the saved state. The next save always writes, so a loaded state is re-checked."""
        with open(self.path, encoding="utf-8") as handle:
            state = json.load(handle)
        self._saved_text = None
        return state

    def save(self, state):
        text = json.dumps(state, indent=1, sort_keys=True)
        if text == self._saved_text:
            return
        os.makedirs(self._dir, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, self.path)
        _fsync_directory(self._dir)
        self._saved_text = text


def _fsync_directory(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

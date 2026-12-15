"""Saves the club's data as one JSON file, written whole so a crash cannot leave half of it."""

import json
import os

from .errors import StartupError


class Store:
    def __init__(self, path):
        self._path = path

    def exists(self):
        return os.path.exists(self._path)

    def read(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError) as exc:
            raise StartupError(f"{self._path} could not be read: {exc}") from exc
        if not isinstance(data, dict):
            raise StartupError(f"{self._path} is damaged: it does not hold the club's data")
        return data

    def write(self, data):
        temp = self._path + ".tmp"
        with open(temp, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, self._path)

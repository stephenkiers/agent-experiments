"""Saving the club's data as one JSON document, `DATA_DIR/state.json`.

A save writes a new file and renames it over the old one, so a crash leaves either the
old state or the new state on disk, never a half-written file.
"""

import json
import os

from .errors import StartupError

FILE_NAME = "state.json"
VERSION = 1
REQUIRED_KEYS = ("version", "next_id", "members", "trips", "sessions", "login_tokens",
                 "link_requests", "log", "mail_failures")


def new_state():
    return {
        "version": VERSION,
        "next_id": 1,
        "members": [],
        "trips": [],
        "sessions": [],
        "login_tokens": [],
        "link_requests": {},
        "log": [],
        "mail_failures": [],
    }


def check_document(document, where):
    """Refuse a document that is not a club export. Raises StartupError."""
    if not isinstance(document, dict) or any(key not in document for key in REQUIRED_KEYS):
        raise StartupError(f"{where} is not a club export, so the server will not start.")
    if document["version"] != VERSION:
        raise StartupError(f"{where} is from a different version of this service.")
    for key in ("members", "trips", "sessions", "login_tokens", "log", "mail_failures"):
        if not isinstance(document[key], list):
            raise StartupError(f"{where} has a damaged {key} list, so the server will not start.")
    return document


class Store:
    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, FILE_NAME)

    @property
    def path(self):
        return self._path

    def exists(self):
        return os.path.exists(self._path)

    def load(self):
        try:
            with open(self._path, encoding="utf-8") as handle:
                document = json.load(handle)
        except json.JSONDecodeError as error:
            raise StartupError(
                f"The data file {self._path} is damaged (line {error.lineno}), "
                "so the server will not start."
            ) from error
        return check_document(document, f"The data file {self._path}")

    def save(self, state):
        directory = os.path.dirname(self._path)
        temporary = self._path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(state, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, self._path)
        descriptor = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)

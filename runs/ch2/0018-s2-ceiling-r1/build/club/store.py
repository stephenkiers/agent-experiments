"""All of the club's data: one JSON document, rewritten safely on every change.

A club of a few hundred people fits comfortably in memory, so this stays simple:
every change happens under one lock, is written to a temporary file, flushed to
disk and renamed over the old file. A change is only answered once it is on disk.
"""

import json
import os
import threading
from contextlib import contextmanager

from .errors import StartupError


def empty_state():
    return {
        "version": 1,
        "next_member_id": 1,
        "next_trip_id": 1,
        "next_mail_id": 1,
        "members": {},        # id (as text) -> member
        "trips": {},          # id (as text) -> trip, including its bookings
        "log": [],            # what organisers did, and when
        "mail_queue": [],     # written but not yet sent
        "mail_failures": [],
        "login_tokens": {},   # hash -> {member_id, expires_at}
        "sessions": {},       # hash -> {member_id, expires_at}
        "login_requests": {}, # address -> times a link was asked for
    }


class Store:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "state.json")
        self._lock = threading.RLock()
        self._saved = None   # the text on disk, used to skip and to undo writes
        self._state = None

    def exists(self):
        return os.path.exists(self.path)

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                self._saved = handle.read()
            self._state = json.loads(self._saved)
        except (OSError, ValueError) as error:
            raise StartupError(f"Cannot read the data file {self.path}: {error}")

    def create(self, state):
        self._state = state
        self._write(json.dumps(state))

    @contextmanager
    def transaction(self):
        """Yield the state. Changes are saved on success and undone on any error."""
        with self._lock:
            try:
                yield self._state
                text = json.dumps(self._state)
                if text != self._saved:
                    self._write(text)
            except BaseException:
                self._state = json.loads(self._saved)
                raise

    def _write(self, text):
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, self.path)
        directory = os.open(os.path.dirname(self.path) or ".", os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        self._saved = text

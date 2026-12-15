"""All saved data: one JSON file, replaced atomically, guarded by one lock.

Every request runs in one transaction. If it fails half way, the data is
reloaded from disk, so a refused request never leaves anything behind.
"""

import json
import os
import threading
from contextlib import contextmanager


def empty_state():
    return {
        "counters": {"member": 0, "trip": 0},
        "members": {},      # id (as text) -> member
        "trips": {},        # id (as text) -> trip
        "sessions": {},     # sha256 of session -> {member_id, expires}
        "login_links": {},  # sha256 of token -> {member_id, expires}
        "login_requests": {},  # normalised address -> [times a link was issued]
        "mail_queue": [],   # mails not yet delivered
        "log": [],
    }


class Store:
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.path = data_dir / "state.json"
        self.lock = threading.RLock()
        self.fresh = not self.path.exists()
        self.data = empty_state() if self.fresh else self._read()

    def _read(self):
        with open(self.path) as handle:
            return json.load(handle)

    def _write(self):
        temp = self.data_dir / "state.json.tmp"
        with open(temp, "w") as handle:
            json.dump(self.data, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, self.path)

    def save(self):
        with self.lock:
            self._write()

    @contextmanager
    def transaction(self, write=True):
        with self.lock:
            try:
                yield self.data
            except BaseException:
                self.data = empty_state() if not self.path.exists() else self._read()
                raise
            if write:
                self._write()

    def next_id(self, kind):
        self.data["counters"][kind] += 1
        return self.data["counters"][kind]

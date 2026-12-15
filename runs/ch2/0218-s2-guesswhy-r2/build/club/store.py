"""All saved state: one JSON file written atomically, guarded by one lock."""
import copy
import json
import os
import threading
from contextlib import contextmanager


def write_json_atomic(path, data):
    """Write so that a crash leaves either the old file or the new one, never half."""
    tmp = "%s.tmp-%d" % (path, threading.get_ident())
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def empty_state():
    return {
        "counters": {},
        "members": {},  # str(id) -> member
        "tokens": {},  # login token -> {member_id, expires_at}
        "sessions": {},  # session -> {member_id, expires_at}
        "login_attempts": {},  # normalised email -> [iso times]
        "trips": {},  # str(id) -> trip
        "log": [],  # audit trail, oldest first
        "mail": {},  # str(id) -> mail not yet delivered (or given up on)
    }


class Store:
    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "state.json")
        self.lock = threading.RLock()
        self.data = self._load()

    def _load(self):
        state = empty_state()
        if os.path.exists(self._path):
            with open(self._path, encoding="utf-8") as handle:
                state.update(json.load(handle))
        return state

    def save(self):
        write_json_atomic(self._path, self.data)

    def next_id(self, kind):
        number = self.data["counters"].get(kind, 0) + 1
        self.data["counters"][kind] = number
        return number

    @contextmanager
    def transaction(self):
        """Hold the lock; save on success; on any error throw the half-done changes away."""
        with self.lock:
            before = copy.deepcopy(self.data)
            try:
                yield self.data
                self.save()
            except BaseException:
                self.data = before
                raise

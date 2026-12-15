"""Storage: the whole club state in one JSON file, DATA_DIR/club.json.

Every change happens inside `Store.transaction()`. The state is saved only if
the block finishes without an error and something actually changed, so a
refused request leaves no trace. A file lock keeps other processes (such as
the import command) from interleaving with the server.
"""

import fcntl
import json
import os
import threading
from contextlib import contextmanager
from pathlib import Path


def empty_state():
    return {
        "initialised": False,  # becomes True once the first organiser exists
        "counters": {"member": 0, "trip": 0},
        "members": {},  # keyed by str(member id)
        "trips": {},  # keyed by str(trip id)
        "sessions": {},  # keyed by sha256 of the session token
        "login_tokens": {},  # keyed by sha256 of the login token
        "login_requests": [],  # {"email": sha256 of address, "at"}; kept for an hour
        "log": [],  # the history that GET /log reads
        "mail_queue": [],  # mail waiting to be sent
        "mail_failures": [],  # mail that failed to send, kept for GET /mail/failures
    }


def _snapshot(state):
    return json.dumps(state, sort_keys=True)


class Store:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.path = self.data_dir / "club.json"
        self._lock_path = self.data_dir / "club.lock"
        self._thread_lock = threading.RLock()

    @contextmanager
    def transaction(self):
        """Yield the club state to change it. Saved on a clean exit if it changed."""
        with self._thread_lock:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with open(self._lock_path, "a") as lock_file:
                fcntl.flock(lock_file, fcntl.LOCK_EX)
                try:
                    state = self._read()
                    before = _snapshot(state)
                    yield state
                    if _snapshot(state) != before:
                        self._write(state)
                finally:
                    fcntl.flock(lock_file, fcntl.LOCK_UN)

    def _read(self):
        if not self.path.exists():
            return empty_state()
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _write(self, state):
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(state, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self.path)

"""All saved data: one JSON file, replaced atomically, so a crash never leaves half a write."""
import json
import os
import threading


def empty_state():
    return {
        "counters": {"member": 1, "trip": 1, "log": 1, "mail": 1},
        "members": {},        # id (as text) -> member
        "trips": {},          # id (as text) -> trip
        "tokens": {},         # sha256 of login token -> {member_id, expires}
        "sessions": {},       # sha256 of session -> {member_id, expires}
        "login_requests": {},  # normalised address -> [epoch seconds]
        "mail_queue": [],     # mail not yet sent, or failed
        "log": [],            # audit trail
    }


class Store:
    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "state.json")
        self.lock = threading.RLock()
        if os.path.exists(self._path):
            with open(self._path, encoding="utf-8") as handle:
                self._saved = handle.read()
            self.state = json.loads(self._saved)
            for key, value in empty_state().items():
                self.state.setdefault(key, value)
        else:
            self.state = empty_state()
            self._saved = None
            self.commit()

    def commit(self):
        """Write the state if it changed since the last commit."""
        text = json.dumps(self.state, indent=1, sort_keys=True)
        if text == self._saved:
            return
        tmp = self._path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, self._path)
        self._saved = text

    def rollback(self):
        """Throw away changes made since the last commit (used when a call fails)."""
        self.state = json.loads(self._saved) if self._saved else empty_state()

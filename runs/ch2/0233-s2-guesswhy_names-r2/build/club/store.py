"""All saved data: one JSON document, written atomically."""

import json
import os


def empty_state():
    return {
        "next_member": 1,
        "next_trip": 1,
        "members": {},       # str(id) -> member
        "trips": {},         # str(id) -> trip
        "tokens": {},        # login token -> {member_id, expires}
        "sessions": {},      # session -> {member_id, expires}
        "link_requests": {}, # normalised email -> [epoch seconds]
        "log": [],           # audit entries
        "queue": [],         # mail waiting to be sent or retried
        "failures": [],      # mail given up on
    }


class Store:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "state.json")
        self.tmp = os.path.join(data_dir, "state.json.tmp")
        self.state = empty_state()
        self._saved = None
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                self.state.update(json.load(f))
        self._saved = json.dumps(self.state)

    def save_if_changed(self):
        blob = json.dumps(self.state)
        if blob == self._saved:
            return
        with open(self.tmp, "w", encoding="utf-8") as f:
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
        os.replace(self.tmp, self.path)
        self._saved = blob

    def rollback(self):
        """Throw away unsaved changes after a failure."""
        self.state = json.loads(self._saved)

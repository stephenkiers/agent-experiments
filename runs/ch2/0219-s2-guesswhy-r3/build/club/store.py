"""All saved data: one JSON file, rewritten atomically and flushed to disk on every change."""
import json
import os

EMPTY = {
    "seq": {"member": 0, "trip": 0, "mail": 0, "log": 0},
    "members": {},       # str(id) -> member
    "trips": {},         # str(id) -> trip (with its signups)
    "login_tokens": {},  # sha256(token) -> {member_id, expires}
    "sessions": {},      # sha256(session) -> {member_id, expires}
    "login_requests": {},  # normalised address -> [time of each request, epoch seconds]
    "mail_queue": [],    # emails not yet delivered (including failed ones)
    "log": [],           # audit trail, oldest first
}


class Store:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "state.json")
        self.data_dir = data_dir
        self.data = self._read()

    def _read(self):
        data = json.loads(json.dumps(EMPTY))
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                data.update(json.load(f))
        return data

    def reload(self):
        """Throw away unsaved changes (used after an unexpected error)."""
        self.data = self._read()

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)
        fd = os.open(self.data_dir, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def next_id(self, kind):
        self.data["seq"][kind] += 1
        return self.data["seq"][kind]

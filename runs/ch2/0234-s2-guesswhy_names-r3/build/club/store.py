"""All saved data: one JSON file, replaced atomically.

A request changes `store.data` and then calls `save_if_changed()` before the
reply goes out, so anything the client was told is on disk. If a request fails
half way, `reload()` throws the half-made changes away.
"""
import json
import os


def new_state():
    return {
        "next_member_id": 1,
        "next_trip_id": 1,
        "mail_seq": 0,
        "members": [],
        "trips": [],
        "login_tokens": {},     # sha256(token) -> {member_id, expires_at}
        "sessions": {},         # sha256(token) -> {member_id, expires_at}
        "login_requests": {},   # email -> [ISO times of links sent/counted]
        "mail_queue": [],       # mail not yet delivered (new, or failed and retrying)
        "log": [],              # oldest first; served newest first
    }


class Store:
    def __init__(self, path):
        self.path = path
        self.data = None
        self._saved = None
        self.reload()

    def reload(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                text = handle.read()
            self.data = json.loads(text)
            self._saved = self._dump()
        except FileNotFoundError:
            self.data = new_state()
            self._saved = None

    def _dump(self):
        return json.dumps(self.data, sort_keys=True, separators=(",", ":"))

    def save_if_changed(self):
        text = self._dump()
        if text == self._saved:
            return False
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, self.path)
        self._saved = text
        return True

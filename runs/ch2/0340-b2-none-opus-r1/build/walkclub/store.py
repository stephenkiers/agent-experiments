"""Persistence: the whole club fits comfortably in one JSON file.

With ~200 members and a handful of trips a month, loading everything into
memory and rewriting DATA_DIR/state.json after each change is simple and
plenty fast. Writes go to a temporary file which is then renamed over the
old one, so a crash never leaves a half-written state file.
"""

import json
import os

STATE_VERSION = 1


def empty_state():
    return {
        "version": STATE_VERSION,
        "next_member_id": 1,
        "next_trip_id": 1,
        # str(id) -> member record (see service.Club.add_member)
        "members": {},
        # str(id) -> trip record (see service.Club.create_trip)
        "trips": {},
        # sha256(token) -> {"member_id", "expires_at"}; one-time login links
        "login_tokens": {},
        # sha256(session) -> {"member_id", "expires_at"}
        "sessions": {},
    }


class Store:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "state.json")
        self.tmp_path = os.path.join(data_dir, "tmp", "state.json.tmp")
        os.makedirs(os.path.dirname(self.tmp_path), exist_ok=True)

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                state = json.load(f)
        except FileNotFoundError:
            return empty_state()
        if state.get("version") != STATE_VERSION:
            raise RuntimeError("unsupported state file version in %s" % self.path)
        return state

    def save(self, state):
        with open(self.tmp_path, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
        os.replace(self.tmp_path, self.path)

"""Saving state to disk and writing outgoing mail.

All data is one JSON document, `DATA_DIR/state.json`, replaced atomically on every change.
For a club of a few hundred members this is small, easy to back up and easy to inspect.
"""

import itertools
import json
import os
import time

from .timeutil import format_time


def empty_state():
    return {
        "next_id": {"member": 1, "trip": 1, "booking": 1},
        "members": {},       # str(id) -> member
        "trips": {},         # str(id) -> trip (each with its own "bookings" list)
        "login_tokens": {},  # token -> {"member_id", "expires_at"}
        "sessions": {},      # token -> {"member_id", "expires_at"}
    }


def _write_atomically(path, data, tmp_dir):
    tmp_path = os.path.join(tmp_dir, os.path.basename(path) + f".{os.getpid()}.tmp")
    with open(tmp_path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp_path, path)


class StateStore:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "state.json")
        self.tmp_dir = os.path.join(data_dir, "tmp")
        os.makedirs(self.tmp_dir, exist_ok=True)

    def load(self):
        if not os.path.exists(self.path):
            return empty_state()
        with open(self.path, encoding="utf-8") as handle:
            return json.load(handle)

    def save(self, state):
        _write_atomically(self.path, state, self.tmp_dir)


class Outbox:
    """Writes each outgoing email as one JSON file in `DATA_DIR/outbox/`."""

    def __init__(self, data_dir):
        self.dir = os.path.join(data_dir, "outbox")
        self.tmp_dir = os.path.join(data_dir, "tmp")
        os.makedirs(self.dir, exist_ok=True)
        os.makedirs(self.tmp_dir, exist_ok=True)
        self._counter = itertools.count(1)

    def send(self, to, subject, body, kind, now):
        message = {"to": to, "subject": subject, "body": body, "kind": kind,
                   "sent_at": format_time(now)}
        # Real-time nanoseconds plus a counter keep names unique and in sending order.
        name = f"{time.time_ns()}-{next(self._counter):06d}-{kind}.json"
        _write_atomically(os.path.join(self.dir, name), message, self.tmp_dir)

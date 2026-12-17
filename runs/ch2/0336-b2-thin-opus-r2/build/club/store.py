"""Persistence: one JSON state file plus the mail outbox, both under DATA_DIR.

All reads and changes happen inside `Store.transaction()`, which holds a
single lock. A write transaction saves the state atomically when it ends and
only then writes the queued emails; if it raises, the state is rolled back
and no email is sent.
"""

import copy
import json
import os
import threading
import time
from contextlib import contextmanager


def _write_atomically(path, text, tmp_dir):
    tmp_path = os.path.join(tmp_dir, os.path.basename(path) + ".tmp")
    with open(tmp_path, "w", encoding="utf-8") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp_path, path)


def empty_state():
    return {
        "version": 1,
        "next_id": {"member": 1, "trip": 1, "booking": 1},
        "members": {},       # str(id) -> member
        "trips": {},         # str(id) -> trip (with its bookings)
        "login_tokens": {},  # sha256(token) -> {member_id, expires_at}
        "sessions": {},      # sha256(session) -> {member_id, expires_at}
    }


class Outbox:
    """Writes each email as one JSON file in DATA_DIR/outbox/."""

    def __init__(self, data_dir, tmp_dir):
        self.dir = os.path.join(data_dir, "outbox")
        self._tmp_dir = tmp_dir
        self._counter = 0
        os.makedirs(self.dir, exist_ok=True)

    def write(self, mail):
        self._counter += 1
        name = f"{time.time_ns()}-{self._counter:06d}-{mail['kind']}.json"
        _write_atomically(os.path.join(self.dir, name),
                          json.dumps(mail, indent=2, ensure_ascii=False),
                          self._tmp_dir)


class Store:
    def __init__(self, data_dir):
        os.makedirs(data_dir, exist_ok=True)
        self._tmp_dir = os.path.join(data_dir, ".tmp")
        os.makedirs(self._tmp_dir, exist_ok=True)
        self._path = os.path.join(data_dir, "state.json")
        self._lock = threading.RLock()
        self._depth = 0
        self._pending_mail = []
        self.outbox = Outbox(data_dir, self._tmp_dir)
        self.data = self._load()

    def _load(self):
        if not os.path.exists(self._path):
            return empty_state()
        with open(self._path, encoding="utf-8") as handle:
            return json.load(handle)

    def _save(self):
        _write_atomically(self._path, json.dumps(self.data, indent=1),
                          self._tmp_dir)

    def next_id(self, kind):
        value = self.data["next_id"][kind]
        self.data["next_id"][kind] = value + 1
        return value

    def queue_mail(self, mail):
        self._pending_mail.append(mail)

    @contextmanager
    def transaction(self, write=True):
        with self._lock:
            if self._depth:  # nested: the outer transaction owns save/rollback
                self._depth += 1
                try:
                    yield
                finally:
                    self._depth -= 1
                return
            snapshot = copy.deepcopy(self.data) if write else None
            self._pending_mail = []
            self._depth = 1
            try:
                yield
            except BaseException:
                if write:
                    self.data = snapshot
                self._pending_mail = []
                raise
            finally:
                self._depth = 0
            if write:
                self._save()
                mail, self._pending_mail = self._pending_mail, []
                for item in mail:
                    self.outbox.write(item)

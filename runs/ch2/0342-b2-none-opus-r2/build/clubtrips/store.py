"""Persistent state, kept as one JSON file under DATA_DIR.

The club is small (a few hundred members, a handful of trips a month), so the
whole state lives in memory and is rewritten atomically after every change.

All reads and changes go through `Store.transaction()`, which:

* holds a lock, so requests and the reminder scheduler never interleave;
* hands out a *copy* of the state, so a change that fails half-way (an
  ApiError raised after some edits) leaves nothing behind;
* saves the state and then delivers any queued emails only if the block
  finishes without raising.
"""

import copy
import json
import os
import threading
from contextlib import contextmanager
from pathlib import Path

from .mailer import Outbox

SCHEMA_VERSION = 1


def _empty_state():
    return {
        "version": SCHEMA_VERSION,
        "next_id": {"member": 1, "trip": 1},
        "members": {},       # str(id) -> member
        "trips": {},         # str(id) -> trip
        "login_tokens": {},  # sha256(token) -> {"member_id", "expires_at"}
        "sessions": {},      # sha256(session) -> {"member_id", "created_at"}
    }


class Transaction:
    def __init__(self, state):
        self.state = state
        self.mail = []

    def new_id(self, kind):
        value = self.state["next_id"][kind]
        self.state["next_id"][kind] = value + 1
        return value

    def send(self, to, subject, body, kind):
        """Queue an email; it is written to the outbox only if the change is saved."""
        self.mail.append({"to": to, "subject": subject, "body": body, "kind": kind})


class Store:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._path = self.data_dir / "club.json"
        self._lock = threading.RLock()
        self.outbox = Outbox(self.data_dir)
        self.is_new = not self._path.exists()
        self._state = self._load()

    def _load(self):
        if self.is_new:
            return _empty_state()
        with open(self._path, encoding="utf-8") as f:
            return json.load(f)

    def _save(self, state):
        tmp = self._path.with_suffix(".json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self._path)

    def peek(self, fn):
        """Call fn(state) under the lock, for read-only checks. fn must not modify state."""
        with self._lock:
            return fn(self._state)

    @contextmanager
    def transaction(self):
        with self._lock:
            tx = Transaction(copy.deepcopy(self._state))
            yield tx
            if tx.state != self._state or self.is_new:
                self._save(tx.state)
            self._state = tx.state
            self.is_new = False
            for message in tx.mail:
                self.outbox.write(message)

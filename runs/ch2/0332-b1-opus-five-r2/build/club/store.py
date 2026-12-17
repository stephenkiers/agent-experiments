"""Crash-safe storage with serialised writes.

All saved data is one JSON document, ``DATA_DIR/state.json``. A club of a few
hundred members fits comfortably, and one document keeps the export simple.

* **Serialised.** Every change runs inside ``store.transaction()``, which holds
  a single lock, so two requests can never interleave their changes: if many
  people rush for the last place, they are handled strictly one after another.
* **All or nothing.** A transaction works on a copy of the data. If the code
  inside raises, the copy is thrown away and nothing changes.
* **Crash-safe.** On success the new document is written to a temporary file,
  flushed to disk (fsync), and renamed over ``state.json`` (an atomic step),
  then the directory is flushed. Only after that does the transaction return,
  so any change a caller has been told about survives ``kill -9`` or a power
  cut. A crash part-way leaves the previous complete file in place.

Readers use ``store.read()``, which holds the same lock for a consistent view;
they must not change what they read.

Later features add their own top-level keys with ``register_section``; a key
missing from an older saved file is filled with its empty value on load.
"""

import copy
import json
import os
import threading
from contextlib import contextmanager

STATE_FILE = "state.json"
FORMAT_VERSION = 1

# Top-level sections of the saved document and their empty values.
_SECTIONS = {
    "format_version": FORMAT_VERSION,
    # Next id to hand out, per kind of record: {"member": 3, "trip": 7, ...}
    "counters": {},
    # Members by id (as a string, since JSON object keys are strings).
    "members": {},
    # Logged-in sessions by sha256 of the session token. See auth.py.
    "sessions": {},
    # Scheduled jobs by key. See jobs.py.
    "jobs": {},
    # Mail not yet delivered, oldest first. See mail/mailer.py.
    "mail": [],
}


def register_section(name, empty_value):
    """Declare a new top-level section (call at import time, before loading)."""
    if name in _SECTIONS and _SECTIONS[name] != empty_value:
        raise ValueError(f"section {name!r} already registered with a different value")
    _SECTIONS[name] = empty_value


class StorageError(Exception):
    pass


class Store:
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.path = os.path.join(data_dir, STATE_FILE)
        self._lock = threading.RLock()
        self._in_transaction = False
        self._state = self._load()

    # -- public API ------------------------------------------------------

    @contextmanager
    def transaction(self):
        """Yield a working copy of the data; save it if the block succeeds."""
        with self._lock:
            if self._in_transaction:
                raise RuntimeError("transactions cannot be nested")
            self._in_transaction = True
            try:
                working = copy.deepcopy(self._state)
                yield working
                self._write(working)
                self._state = working
            finally:
                self._in_transaction = False

    @contextmanager
    def read(self):
        """Yield the current data for reading only, under the lock."""
        with self._lock:
            yield self._state

    def is_empty(self):
        """True if nothing has been saved yet (no members, no other records)."""
        with self.read() as state:
            return not state["members"] and not state["counters"]

    # -- loading and saving ----------------------------------------------

    def _load(self):
        os.makedirs(self.data_dir, exist_ok=True)
        try:
            with open(self.path, encoding="utf-8") as f:
                state = json.load(f)
        except FileNotFoundError:
            state = {}
        except (OSError, ValueError) as exc:
            # Never start over a damaged file: it may be the club's only copy.
            raise StorageError(f"cannot read saved data in {self.path}: {exc}") from None
        if not isinstance(state, dict):
            raise StorageError(f"saved data in {self.path} is not a JSON object")
        version = state.get("format_version", FORMAT_VERSION)
        if version != FORMAT_VERSION:
            raise StorageError(f"saved data in {self.path} has unknown format_version {version!r}")
        for name, empty in _SECTIONS.items():
            if name not in state:
                state[name] = copy.deepcopy(empty)
        return state

    def _write(self, state):
        data = json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        write_file_durably(self.path, data)


def write_file_durably(path, data):
    """Atomically replace ``path`` with ``data`` (bytes), surviving crashes."""
    directory = os.path.dirname(path)
    tmp = f"{path}.tmp-{os.getpid()}-{threading.get_ident()}"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    fsync_directory(directory)


def fsync_directory(directory):
    try:
        fd = os.open(directory, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass  # not supported on every platform; the rename is still atomic
    finally:
        os.close(fd)


def next_id(state, kind):
    """Hand out the next integer id for ``kind`` (e.g. "member", "trip")."""
    counters = state["counters"]
    value = counters.get(kind, 1)
    counters[kind] = value + 1
    return value

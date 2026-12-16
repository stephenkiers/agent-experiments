"""Crash-safe storage for all of the service's data.

All data lives in one JSON document, ``DATA_DIR/state.json``, held in memory
and guarded by one lock.  That gives two guarantees the club asked for:

* **Serialised writes.**  ``with store.transaction() as state:`` holds the lock
  for the whole read-check-change sequence, so two simultaneous requests can
  never both take the last place, and a request is never half-applied.
* **Durability.**  When the ``with`` block ends without an exception, the whole
  document is written to a temporary file, fsync'd, and renamed over
  state.json (then the folder is fsync'd).  A rename is atomic, so after a
  crash or ``kill -9`` the file holds either the old or the new state, never a
  mix.  The reply is only sent after this, so a confirmed change survives.

If the block raises, the in-memory state is rolled back to the last committed
version, so a refused request leaves no trace.

Transactions may nest (for example a helper that opens its own transaction
called from inside a handler's); the inner one joins the outer and only the
outermost commits.  Use ``store.read()`` for look-ups that change nothing: it
takes the lock for a consistent view but never writes.

Layout of the document (later features add their own top-level keys to
``empty_state``; older files are filled in with any missing keys on load):

    format      version of this layout
    next_id     {"member": 3, ...} counters for ``next_id()``
    members     {"<id>": member record}  (keys are strings because JSON)
    sessions    {"<sha256 of token>": {"member_id", "created_at", "expires_at"}}
    login_links {"<sha256 of token>": {"member_id", "created_at", "expires_at"}}
    login_requests {"<sha256 of address>": [UTC times of recent link requests]}
    trips       {"<id>": trip record with its bookings, see trips.py}
    jobs        {"<key>": timed job, see runner.py}
    mail        {"<id>": outgoing mail not yet delivered, see mail.py}
    log         [organiser-readable action records, oldest first, see actionlog.py]
"""

import json
import logging
import os
import threading
from contextlib import contextmanager

log = logging.getLogger(__name__)

FORMAT = 1
STATE_FILE = "state.json"


class StoreError(Exception):
    """The data file exists but cannot be used; the server must not start."""


def empty_state():
    return {
        "format": FORMAT,
        "next_id": {},
        "members": {},
        "sessions": {},
        "login_links": {},
        "login_requests": {},
        "trips": {},
        "jobs": {},
        "mail": {},
        "log": [],
    }


def next_id(state, kind):
    """Hand out the next whole-number id for ``kind`` ("member", "trip", ...).

    Ids are never reused, even after a record is erased.
    """
    number = state["next_id"].get(kind, 1)
    state["next_id"][kind] = number + 1
    return number


class Store:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, STATE_FILE)
        self._dir = data_dir
        self._lock = threading.RLock()
        self._local = threading.local()
        self.is_new = not os.path.exists(self.path)
        if self.is_new:
            self._state = empty_state()
            self._committed = json.dumps(self._state)
            self._write(self._committed)
        else:
            self._committed = self._load()
            self._state = json.loads(self._committed)
            for key, value in empty_state().items():
                self._state.setdefault(key, value)

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                text = handle.read()
            state = json.loads(text)
        except (OSError, ValueError) as error:
            raise StoreError(f"{self.path} cannot be read ({error}). It has been left untouched; "
                             "restore it from a backup copy of the data folder.")
        if not isinstance(state, dict) or state.get("format") != FORMAT:
            raise StoreError(f"{self.path} is not a data file this version understands.")
        return text

    @contextmanager
    def transaction(self):
        """Lock, hand out the state to change, and save it durably on success."""
        with self._lock:
            depth = getattr(self._local, "depth", 0)
            self._local.depth = depth + 1
            try:
                yield self._state
            except BaseException:
                if depth == 0:
                    self._state = json.loads(self._committed)
                raise
            else:
                if depth == 0:
                    self._commit()
            finally:
                self._local.depth = depth

    @contextmanager
    def read(self):
        """Lock and hand out the state for reading only.  Do not change it."""
        with self._lock:
            yield self._state

    def _commit(self):
        try:
            text = json.dumps(self._state, separators=(",", ":"), sort_keys=True)
        except (TypeError, ValueError):
            self._state = json.loads(self._committed)
            raise
        if text == self._committed:
            return
        try:
            self._write(text)
        except BaseException:
            # Not saved, so it did not happen: forget the change.
            self._state = json.loads(self._committed)
            raise
        self._committed = text

    def _write(self, text):
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, self.path)
        directory = os.open(self._dir, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)


def write_file_atomically(path, text, scratch_dir):
    """Write a whole file so that readers see either nothing or all of it.

    The file is first written in ``scratch_dir`` (which must be on the same
    disk) so that someone listing the target folder never sees a partial file.
    """
    os.makedirs(scratch_dir, exist_ok=True)
    temporary = os.path.join(scratch_dir, f"{os.path.basename(path)}.{threading.get_ident()}.tmp")
    with open(temporary, "w", encoding="utf-8") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)

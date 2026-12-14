"""Everything the service remembers, in DATA_DIR/state.json.

One lock guards the lot: the group is small, and it means no two requests can
interleave. Changes go through `transaction()`, which works on a copy and saves
it atomically, so a refusal or a crash part-way leaves nothing half done. Mail
waiting to be sent is part of the same state, so an action and its mail are
saved together.

Each claim is also written to DATA_DIR/claims/<number>.json for people to read.
Those files are copies; state.json is the record.
"""
import copy
import json
import logging
import os
import tempfile
import threading
from contextlib import contextmanager

log = logging.getLogger(__name__)


def write_json(path, value, scratch_dir):
    """Replace `path` with `value` so that readers see the old file or the new one."""
    handle, temporary = tempfile.mkstemp(dir=scratch_dir, suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(value, out, indent=2, ensure_ascii=False)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise
    directory = os.open(os.path.dirname(path), os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


class Store:
    def __init__(self, data_dir, initial_state, claim_view):
        self.data_dir = data_dir
        self.lock = threading.RLock()
        self._path = os.path.join(data_dir, "state.json")
        self._claims_dir = os.path.join(data_dir, "claims")
        self._claim_view = claim_view
        os.makedirs(self._claims_dir, exist_ok=True)
        try:
            with open(self._path, encoding="utf-8") as handle:
                self.state = json.load(handle)
        except FileNotFoundError:
            self.state = initial_state()
            write_json(self._path, self.state, data_dir)
        # Repairs any copy that was missed if we were stopped mid-save.
        for claim_id in self.state["claims"]:
            self._write_claim(claim_id)

    @contextmanager
    def transaction(self):
        with self.lock:
            before = self.state
            draft = copy.deepcopy(before)
            yield draft
            if draft == before:
                return
            write_json(self._path, draft, self.data_dir)
            self.state = draft
            for claim_id, claim in draft["claims"].items():
                if before["claims"].get(claim_id) != claim:
                    self._write_claim(claim_id)

    def _write_claim(self, claim_id):
        path = os.path.join(self._claims_dir, f"{claim_id}.json")
        try:
            view = self._claim_view(self.state, self.state["claims"][claim_id])
            write_json(path, view, self.data_dir)
        except OSError:
            # The change itself is already saved; do not report it as failed.
            log.exception("Could not write %s", path)

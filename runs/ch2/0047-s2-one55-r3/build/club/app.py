"""Saved state, transactions on it, and delivery of the mail they produce.

All data lives in DATA_DIR/state.json. A change is made to a copy of the state and saved in one
atomic write, together with the emails it causes; only then are the emails written to the outbox.
So a refused or failed request changes nothing, and a restart neither loses nor repeats an email.
"""

import copy
import json
import os
import threading
from contextlib import contextmanager

from . import reminders
from .clock import Clock

EMPTY_STATE = {
    "next_id": 1,
    "next_mail": 1,
    "members": {},
    "trips": {},
    "login_tokens": {},
    "sessions": {},
    "pending_mail": [],
}


def write_json(path, data, temp_path):
    with open(temp_path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=1)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp_path, path)


class Transaction:
    """What the rules work with: a private copy of the state, the settings and one fixed `now`."""

    def __init__(self, state, config, now):
        self.state = state
        self.config = config
        self.now = now

    def new_id(self):
        number = self.state["next_id"]
        self.state["next_id"] += 1
        return number

    def queue_mail(self, to, kind, subject, body, reply_to):
        number = self.state["next_mail"]
        self.state["next_mail"] += 1
        self.state["pending_mail"].append({
            "file": f"{number:08d}.json",
            "message": {"to": to, "kind": kind, "subject": subject, "body": body,
                        "reply_to": reply_to},
        })


class App:
    def __init__(self, data_dir, config):
        self.data_dir = data_dir
        self.config = config
        self.clock = Clock(data_dir)
        self.outbox = data_dir / "outbox"
        self.outbox.mkdir(parents=True, exist_ok=True)
        self._path = data_dir / "state.json"
        self._lock = threading.RLock()
        if self._path.exists():
            self.state = json.loads(self._path.read_text(encoding="utf-8"))
        else:
            self.state = copy.deepcopy(EMPTY_STATE)

    @contextmanager
    def transaction(self):
        """Change the state. Nothing is kept if the block raises."""
        with self._lock:
            tx = Transaction(copy.deepcopy(self.state), self.config, self.clock.now())
            yield tx
            # Any change can make a reminder due (a late sign-up, a new date).
            reminders.send_due(tx)
            if tx.state != self.state:
                self._save(tx.state)
                self.state = tx.state
            self._deliver()

    @contextmanager
    def read(self):
        """Look at the state without changing it."""
        with self._lock:
            yield Transaction(self.state, self.config, self.clock.now())

    def tick(self):
        with self.read() as view:
            due = bool(self.state["pending_mail"]) or reminders.any_due(view)
        if due:
            with self.transaction():
                pass

    def _save(self, state):
        write_json(self._path, state, self.data_dir / "state.json.tmp")

    def _deliver(self):
        """Write pending mail to the outbox. A failure leaves it pending for the next tick."""
        if not self.state["pending_mail"]:
            return
        try:
            for mail in self.state["pending_mail"]:
                write_json(self.outbox / mail["file"], mail["message"],
                           self.data_dir / "mail.tmp")
            sent = dict(self.state, pending_mail=[])
            self._save(sent)
            self.state = sent
        except OSError:
            # The change itself is saved, so the request has succeeded.
            reminders.log.exception("could not write mail; will retry")

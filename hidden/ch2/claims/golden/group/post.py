"""Sending mail.

By default each mail is one JSON file in `DATA_DIR/outbox/`. S1: when `MAIL_COMMAND`
is set, each mail is handed to that command as JSON on standard input instead, so the
group can move to a real mail service without a change here.

E5: mail that cannot be sent waits in the data folder and is tried again until it goes.
"""

from __future__ import annotations

import json
import secrets
import shlex
import subprocess
import time
from pathlib import Path

from .reversals import reversed_is
from .storage import Store


class Post:
    def __init__(self, store: Store, environ):
        self._store = store
        self._outbox = store.dir / "outbox"
        command = (environ.get("MAIL_COMMAND") or "").strip()
        self._command = shlex.split(command) if command and not reversed_is("S1") else None
        self._waiting: list[dict] = store.read("waiting-mail", [])

    def send(self, to: str, subject: str, body: str, kind: str) -> None:
        message = {"to": to, "subject": subject, "body": body, "kind": kind}
        if not self._waiting and self._deliver(message):
            return
        if reversed_is("E5"):
            return
        self._waiting.append(message)
        self._store.write("waiting-mail", self._waiting)

    def try_waiting(self) -> None:
        """Called by the timed work. Keeps the order the mails were written in."""
        sent = 0
        while sent < len(self._waiting) and self._deliver(self._waiting[sent]):
            sent += 1
        if sent:
            self._waiting = self._waiting[sent:]
            self._store.write("waiting-mail", self._waiting)

    def _deliver(self, message: dict) -> bool:
        try:
            if self._command:
                done = subprocess.run(self._command, input=json.dumps(message).encode(),
                                      capture_output=True, timeout=10)
                return done.returncode == 0
            self._outbox.mkdir(exist_ok=True)
            name = f"{time.time_ns()}-{secrets.token_hex(4)}"
            part = self._outbox / f"{name}.part"
            part.write_text(json.dumps(message, indent=1))
            part.replace(self._outbox / f"{name}.json")
            return True
        except (OSError, subprocess.SubprocessError):
            return False

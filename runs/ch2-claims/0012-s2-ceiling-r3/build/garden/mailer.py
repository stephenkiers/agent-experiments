"""Sending mail.

A mail is first saved to the database, as part of whatever caused it. A
background thread then sends it, and keeps trying until it has gone. To change
how mail is sent, change `_send`.
"""

import json
import logging
import os
import signal
import subprocess
import threading
import time

from .files import write_atomically

log = logging.getLogger(__name__)

# A failed mail is tried again after this much real time, or sooner if the
# clock (which now.txt can move) has moved this far.
RETRY_SECONDS = 20
RETRY_CLOCK_SECONDS = 30
COMMAND_TIMEOUT_SECONDS = 30


class Mailer:
    def __init__(self, db, clock, outbox, command=None):
        self.db = db
        self.clock = clock
        self.outbox = outbox
        self.command = command
        self.queued = 0  # lets the web layer see whether a call caused mail
        self._failed = {}  # mail id -> (real time, clock time) of last try
        self._wake = threading.Event()
        self._progress = threading.Condition()
        self._asked = 0
        self._done = 0

    def queue(self, kind, address, subject, body):
        """Call inside a transaction."""
        self.db.run(
            "INSERT INTO mail (kind, address, subject, body) VALUES (?, ?, ?, ?)",
            kind, address, subject, body,
        )
        self.queued += 1
        self.db.after_commit(self._wake.set)

    def start(self):
        threading.Thread(target=self._loop, name="mailer", daemon=True).start()

    def flush(self, timeout):
        """Wait, up to `timeout` seconds, for one more pass over the queue."""
        with self._progress:
            self._asked += 1
            target = self._asked
            self._wake.set()
            self._progress.wait_for(lambda: self._done >= target, timeout)

    def _loop(self):
        while True:
            self._wake.wait(0.25)
            self._wake.clear()
            with self._progress:
                target = self._asked
            try:
                self._deliver_due()
            except Exception:
                log.exception("Mail pass failed; will try again")
            with self._progress:
                self._done = target
                self._progress.notify_all()

    def _deliver_due(self):
        with self.db.transaction():
            waiting = self.db.all("SELECT * FROM mail ORDER BY id")
        for mail in waiting:
            if not self._is_due(mail["id"]):
                continue
            message = {
                "to": mail["address"],
                "subject": mail["subject"],
                "body": mail["body"],
                "kind": mail["kind"],
            }
            try:
                self._send(mail["id"], message)
            except (OSError, subprocess.SubprocessError) as error:
                log.warning("Could not send mail %s, will retry: %s", mail["id"], error)
                self._failed[mail["id"]] = (time.monotonic(), self.clock.now())
                continue
            with self.db.transaction():
                self.db.run("DELETE FROM mail WHERE id = ?", mail["id"])
            self._failed.pop(mail["id"], None)

    def _is_due(self, mail_id):
        if mail_id not in self._failed:
            return True
        real, clock = self._failed[mail_id]
        return (
            time.monotonic() - real >= RETRY_SECONDS
            or abs((self.clock.now() - clock).total_seconds()) >= RETRY_CLOCK_SECONDS
        )

    def _send(self, mail_id, message):
        if self.command:
            self._run_command(json.dumps(message))
        else:
            # The name comes from the id, so sending twice cannot make two files.
            write_atomically(self.outbox / f"{mail_id:08d}.json", json.dumps(message, indent=2))

    def _run_command(self, payload):
        process = subprocess.Popen(
            self.command, shell=True, stdin=subprocess.PIPE, start_new_session=True
        )
        try:
            process.communicate(payload.encode("utf-8"), timeout=COMMAND_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            raise
        if process.returncode != 0:
            raise subprocess.CalledProcessError(process.returncode, self.command)

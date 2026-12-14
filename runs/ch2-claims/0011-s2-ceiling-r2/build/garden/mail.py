"""Outgoing mail.

An action queues its mail in the same transaction as the change it reports, so
neither can happen without the other. A single background thread then sends the
queue, and keeps trying whatever fails.

To move to a different mail service, set MAIL_COMMAND (or add another
"transport": any function that takes the message and raises if it fails).
"""

import json
import logging
import os
import signal
import subprocess
import threading
import time

from . import files

RETRY_SECONDS = 30
COMMAND_TIMEOUT_SECONDS = 30
log = logging.getLogger("garden.mail")


def outbox_transport(data_dir):
    folder = os.path.join(data_dir, "outbox")
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError as error:  # mail waits in the queue until this is put right
        log.warning("Cannot create the outbox: %s", error)

    def send(message, number):
        # Named by queue number, so sending again after a crash overwrites.
        files.write_json(os.path.join(folder, f"{number:08d}.json"), message)

    return send


def command_transport(command):
    def send(message, number):
        process = subprocess.Popen(
            command, shell=True, stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL, start_new_session=True)
        try:
            process.communicate(json.dumps(message).encode("utf-8"),
                                timeout=COMMAND_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            raise
        if process.returncode != 0:
            raise RuntimeError(f"MAIL_COMMAND exited with {process.returncode}")

    return send


class Mailer:
    def __init__(self, db, clock, transport):
        self._db = db
        self._clock = clock
        self._transport = transport
        self._failed = {}  # queue number -> (monotonic time, clock time)
        self._wake = threading.Event()
        self._progress = threading.Condition()
        self._attempted_up_to = 0

    def queue(self, to, kind, subject, body):
        """Call inside the transaction that makes the change."""
        self._db.execute(
            "INSERT INTO mail_queue (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
            to, subject, body, kind)

    def forget(self, to, kind):
        """Drop unsent mail that has been overtaken."""
        self._db.execute("DELETE FROM mail_queue WHERE recipient = ? AND kind = ?", to, kind)

    def settle(self, timeout=2.0):
        """Wait briefly for queued mail to be tried, so it has usually gone by
        the time a call is answered. A slow mail service never blocks for long."""
        newest = self._db.one("SELECT MAX(id) AS id FROM mail_queue")["id"]
        self._wake.set()
        if newest is None:
            return
        with self._progress:
            self._progress.wait_for(lambda: self._attempted_up_to >= newest, timeout)

    def run(self):
        while True:
            self._wake.wait(0.5)
            self._wake.clear()
            try:
                self._send_due()
            except Exception:
                log.exception("Could not work through the mail queue")

    def _is_due(self, number):
        if number not in self._failed:
            return True
        real, clock = self._failed[number]
        return (time.monotonic() - real >= RETRY_SECONDS
                or abs((self._clock.now() - clock).total_seconds()) >= RETRY_SECONDS)

    def _send_due(self):
        for row in self._db.all("SELECT * FROM mail_queue ORDER BY id"):
            number = row["id"]
            if self._is_due(number):
                self._send(number, row)
            with self._progress:
                self._attempted_up_to = max(self._attempted_up_to, number)
                self._progress.notify_all()

    def _send(self, number, row):
        message = {"to": row["recipient"], "subject": row["subject"],
                   "body": row["body"], "kind": row["kind"]}
        try:
            self._transport(message, number)
        except Exception as error:
            log.warning("Mail %s not sent, will try again: %s", number, error)
            self._failed[number] = (time.monotonic(), self._clock.now())
        else:
            self._db.execute("DELETE FROM mail_queue WHERE id = ?", number)
            self._failed.pop(number, None)

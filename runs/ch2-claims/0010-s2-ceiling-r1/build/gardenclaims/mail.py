"""Sending mail.

`queue()` adds a mail to the state inside the caller's transaction. A single
background thread delivers it and removes it once it has gone, trying again
until it does. Delivery is either a file in DATA_DIR/outbox/ or, when
MAIL_COMMAND is set, that command with the mail as JSON on standard input.
"""
import json
import logging
import os
import signal
import subprocess
import threading
import time

from .clock import parse_time
from .store import write_json

log = logging.getLogger(__name__)

RETRY_SECONDS = 30
COMMAND_TIMEOUT_SECONDS = 20


def queue(state, to, subject, body, kind, **extra):
    state["outbox"].append(
        {"id": state["next_mail_id"], "to": to, "subject": subject, "body": body,
         "kind": kind, **extra}
    )
    state["next_mail_id"] += 1


class Mailer:
    def __init__(self, store, clock, command=None):
        self._store = store
        self._clock = clock
        self._command = command
        self._attempts = {}  # mail id -> (monotonic time, service time) of last try
        self._wake = threading.Event()
        self._tried = threading.Condition()

    def start(self):
        threading.Thread(target=self._run, name="mailer", daemon=True).start()

    def flush(self, timeout=1.0):
        """Give newly queued mail a moment to go before we answer a request.

        Never waits for a retry, and never for longer than `timeout`, so a slow
        mail service does not hang the person using the screens.
        """
        def all_tried():
            return all(mail["id"] in self._attempts for mail in self._store.state["outbox"])

        self._wake.set()
        with self._tried:
            self._tried.wait_for(all_tried, timeout)

    def _run(self):
        while True:
            self._wake.wait(0.5)
            self._wake.clear()
            try:
                self._deliver_due()
            except Exception:
                log.exception("Mail delivery failed; will try again")

    def _is_due(self, mail):
        if mail["id"] not in self._attempts:
            return True
        real, service = self._attempts[mail["id"]]
        return (time.monotonic() - real >= RETRY_SECONDS
                or abs((self._clock.now() - service).total_seconds()) >= RETRY_SECONDS)

    def _deliver_due(self):
        due = [mail for mail in self._store.state["outbox"] if self._is_due(mail)]
        due.sort(key=lambda mail: mail["id"] in self._attempts)  # new mail first
        for mail in due:
            # A login link that has run out is no use to anyone.
            expired = "expires" in mail and parse_time(mail["expires"]) <= self._clock.now()
            gone = expired or self._send(mail)
            if gone:
                with self._store.transaction() as state:
                    state["outbox"] = [m for m in state["outbox"] if m["id"] != mail["id"]]
            with self._tried:
                if gone:
                    self._attempts.pop(mail["id"], None)
                else:
                    self._attempts[mail["id"]] = (time.monotonic(), self._clock.now())
                self._tried.notify_all()

    def _send(self, mail):
        message = {key: mail[key] for key in ("to", "subject", "body", "kind")}
        try:
            if self._command:
                self._run_command(message)
            else:
                outbox = os.path.join(self._store.data_dir, "outbox")
                os.makedirs(outbox, exist_ok=True)
                # Named by mail id, so sending again after a crash cannot duplicate it.
                name = f"{mail['id']:06d}-{mail['kind']}.json"
                write_json(os.path.join(outbox, name), message, self._store.data_dir)
            return True
        except (OSError, subprocess.SubprocessError) as error:
            log.warning("Could not send %s mail (will try again): %s", mail["kind"], error)
            return False

    def _run_command(self, message):
        process = subprocess.Popen(
            self._command, shell=True, stdin=subprocess.PIPE, start_new_session=True)
        try:
            process.communicate(json.dumps(message).encode(), timeout=COMMAND_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            raise
        if process.returncode != 0:
            raise subprocess.CalledProcessError(process.returncode, self._command)
